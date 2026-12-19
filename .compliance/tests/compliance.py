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
    for fn in (run_f02,):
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
