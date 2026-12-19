"""Compliance checks, one block per finding. Called from regression.py."""
import os
import subprocess


def run(g):
    req, check, client, login = g['req'], g['check'], g['client'], g['login']
    BASE, HOME, REPO, COMPOSE = g['BASE'], g['HOME'], g['REPO'], g['COMPOSE']
    DOCKER_DIR = os.path.join(REPO, '.compliance', 'docker')

    def sh(args, **kw):
        return subprocess.run(args, capture_output=True, text=True, **kw)

    def in_web(cmd, user='www-data'):
        return sh(COMPOSE + ['exec', '-T', '-u', user, 'web', 'sh', '-c', cmd], cwd=DOCKER_DIR)

    # ---- F-03: web installers removed, key no longer in tracked files ----
    anon, _ = client()
    for p in ('install.php', 'migrate-charset.php'):
        st, h, b = req(anon, HOME + '/' + p + '?key=df-setup-2026')
        check('F-03 %s with old key -> 404 (file removed)' % p, st == 404, st)
    gg = sh(['git', '-C', REPO, 'grep', '-l', 'df-setup-' + '2026', '--', '.', ':!.compliance'])
    check('F-03 old setup key absent from tracked files', gg.stdout.strip() == '', gg.stdout)
    r = in_web('php /var/www/html/web/docforge/app/bin/install-schema.php')
    check('F-03 CLI installer runs', r.returncode == 0 and 'df_reports' in r.stdout, r.stdout + r.stderr)
    for f in ('deploy-ftp.py', 'deploy-files.py'):
        r = sh(['python3', '-c', 'import ast,sys; ast.parse(open(sys.argv[1]).read())', os.path.join(REPO, 'scripts', f)])
        check('deploy script %s compiles' % f, r.returncode == 0, r.stderr)
    src = open(os.path.join(REPO, 'scripts', 'deploy-ftp.py')).read()
    check('F-03 deploy-ftp.py never uploads installers', "NEVER_DEPLOY = {'install.php', 'migrate-charset.php'}" in src)

    g['sh_web'] = lambda cmd: in_web(cmd)
    for fn in (run_f02, run_f05, run_f07, run_f13):
        fn(g)





def run_f02(g):
    req, check, client, login = g['req'], g['check'], g['client'], g['login']
    HOME = g['HOME']
    anon, _ = client()
    for p in ('index.php', 'library.php', 'about.php', 'view.php?id=1', 'docforge_cite.php', 'docforge_redact.php'):
        st, h, b = req(anon, HOME + '/' + p)
        check('F-02 anonymous %s -> login redirect' % p, st == 302 and h.get('Location', '').endswith('login.php'), (st, h.get('Location')))
    for p in ('library.php', 'report.php?id=1', 'download.php?id=1', 'job.php?id=01ARZ3NDEKTSV4RRFFQ69G5FAV'):
        st, h, b = req(anon, HOME + '/api/' + p)
        check('F-02 anonymous GET api/%s -> 401' % p, st == 401, st)
    for p in ('upload.php', 'delete.php', 'merge.php', 'cite_run.php', 'redact_run.php'):
        st, h, b = req(anon, HOME + '/api/' + p, {'id': '1', 'csrf_token': 'x'})
        check('F-02 anonymous POST api/%s -> 401' % p, st == 401, st)
    st, h, b = req(anon, HOME + '/login.php')
    check('F-02 login page reachable -> 200', st == 200 and 'Sign in' in b, st)
    bad, _ = client()
    st, h, b = req(bad, HOME + '/login.php')
    tok = g['csrf_from'](b)
    st, h, b = req(bad, HOME + '/login.php', {'username': 'tester', 'password': 'wrong-password', 'csrf_token': tok})
    st2, h2, b2 = req(bad, HOME + '/api/library.php')
    check('F-02 wrong password does not sign in', st == 200 and st2 == 401, (st, st2))
    st, h, b = req(bad, HOME + '/login.php', {'username': 'tester', 'password': 'harness-pass', 'csrf_token': 'bad'})
    st2, h2, b2 = req(bad, HOME + '/api/library.php')
    check('F-02 login without valid CSRF rejected', st2 == 401, st2)
    s, _ = client()
    login(s)
    st, h, b = req(s, HOME + '/index.php')
    tok = g['csrf_from'](b)
    req(s, HOME + '/logout.php', {'csrf_token': tok})
    st, h, b = req(s, HOME + '/api/library.php')
    check('F-02 after logout API -> 401', st == 401, st)
    # Fail closed with no accounts configured (unit check inside the container).
    r = g['sh_web']("php -r 'require \"/var/www/html/web/docforge/app/core/Auth.php\"; "
                    "echo (int) DocForge\\Core\\Auth::isConfigured(array()), (int) DocForge\\Core\\Auth::isConfigured(array(\"auth\"=>array(\"users\"=>array(\"x\"=>\"\")))), "
                    "(int) DocForge\\Core\\Auth::isConfigured(array(\"auth\"=>array(\"users\"=>array(\"x\"=>password_hash(\"y\", PASSWORD_DEFAULT))))) ;'")
    check('F-02 no accounts / blank hash = not configured (fail closed)', r.stdout.strip() == '001', r.stdout + r.stderr)


def run_f05(g):
    req, check, client, login = g['req'], g['check'], g['client'], g['login']
    HOME, REPO = g['HOME'], g['REPO']
    import json, time, subprocess
    s, _ = client()
    login(s)
    st, h, b = req(s, HOME + '/index.php')
    csrf = g['csrf_from'](b)
    st, j = g['upload'](s, csrf, 'synthetic_dispatch.md', g['FIXTURE'] + b'\nDispatch check.\n')
    state = ''
    rid = None
    for _ in range(40):  # no browser kick: only the server-side dispatch can run it
        st, h, b = req(s, HOME + '/api/job.php?id=' + j.get('job_id', ''))
        try:
            jj = json.loads(b)
        except ValueError:
            jj = {}
        state, rid = jj.get('state', ''), jj.get('report_id')
        if state in ('complete', 'failed'):
            break
        time.sleep(1)
    check('F-05 server-side dispatch (per-job token, POST) completes a job', state == 'complete', state)
    if rid:
        req(s, HOME + '/api/delete.php', {'id': str(rid), 'csrf_token': csrf})
    anon, _ = client()
    st, h, b = req(anon, HOME + '/api/process.php?token=' + g['WORKER_TOKEN'])
    check('F-05 master worker token refused over the web -> 403', st == 403, st)
    st, h, b = req(anon, HOME + '/api/process.php', {'token': g['WORKER_TOKEN']})
    check('F-05 master worker token refused in POST -> 403', st == 403, st)
    logs = subprocess.run(g['COMPOSE'] + ['logs', 'web'], capture_output=True, text=True,
                          cwd=REPO + '/.compliance/docker').stdout
    loop = [l for l in logs.splitlines() if '127.0.0.1 - -' in l and '/web/docforge/home/api/process.php' in l]
    check('F-05 server dispatch is POST with no token in URL', len(loop) > 0 and all('"POST ' in l and 'token=' not in l for l in loop), len(loop))
    src = open(REPO + '/web/docforge/app/config/config.php').read()
    check('F-05 no hard-coded default worker token in config.php', 'df-worker-' + '2026' not in src)


def run_f07(g):
    check = g['check']
    r = g['sh_web']('php /src/.compliance/tests/f07_purge.php')
    out = r.stdout
    check('F-07 defaults (no periods set) delete nothing', 'defaults_keep=1' in out, out + r.stderr)
    check('F-07 configured purge removes report files, rows and job rows', 'configured_purge=1' in out, out + r.stderr)
    check('F-07 log rotates above size limit', 'rotated=1' in out, out + r.stderr)
    r = g['sh_web']('php /var/www/html/web/docforge/app/bin/purge.php')
    check('F-07 purge CLI runs and prints counts only', r.returncode == 0 and r.stdout.strip().startswith('{"reports"'), r.stdout + r.stderr)


def run_f13(g):
    req, check, client, login, HOME = g['req'], g['check'], g['client'], g['login'], g['HOME']
    import re
    s, _ = client()
    login(s)
    st, h, b = req(s, HOME + '/docforge_redact.php')
    check('F-13 Redact page: mask is the default mode', re.search(r'value="mask" checked', b) is not None and re.search(r'value="token" checked', b) is None, st)
    check('F-13 Redact page: re-identification map off by default', re.search(r'id="retainMap"\s*>', b) is not None, st)
    check('F-13 Redact page: says token output is pseudonymised personal data', 'pseudonymised, not anonymous' in b, st)
