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
    for fn in (run_f02, run_f05, run_f07, run_f13, run_f11, run_f04, run_f09, run_f14, run_f12, run_gp, run_f06):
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


def run_f11(g):
    req, check, client, login, HOME, BASE, REPO = g['req'], g['check'], g['client'], g['login'], g['HOME'], g['BASE'], g['REPO']
    import re, subprocess
    s, _ = client()
    login(s)
    st, h, b = req(s, HOME + '/docforge_redact.php')
    ext = re.findall(r'<script[^>]+src="(https?:)?//', b)
    check('F-11 Redact page loads no third-party script', st == 200 and not ext and 'jsdelivr' not in b, ext)
    js = open(REPO + '/web/docforge/js/redact-ocr.js').read()
    check('F-11 redact-ocr.js sets local workerPath/corePath/langPath', all(k in js for k in ('workerPath', 'corePath', 'langPath')))
    for p in ('pdfjs-3.11.174/pdf.min.js', 'pdfjs-3.11.174/pdf.worker.min.js', 'tesseract-5.1.1/tesseract.min.js',
              'tesseract-5.1.1/worker.min.js', 'tesseract-core-5.1.1/tesseract-core-simd-lstm.wasm.js',
              'tesseract-core-5.1.1/tesseract-core-lstm.wasm.js', 'tessdata/4.0.0_best_int/eng.traineddata.gz'):
        st, h, b = req(s, BASE + '/web/docforge/js/vendor/' + p, method='HEAD')
        check('F-11 vendored file served: %s' % p, st == 200, st)
    chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
    if os.path.exists(chrome):
        C = g['COMPOSE'] + ['-f', REPO + '/.compliance/docker/compose.yml']
        for f in ('ocr_check.html', 'ocr_wait.php'):
            subprocess.run(C + ['cp', REPO + '/.compliance/tests/' + f, 'web:/var/www/html/' + f], capture_output=True)
        r = subprocess.run([chrome, '--headless=new', '--disable-gpu', '--no-first-run',
                            '--user-data-dir=' + os.environ.get('TMPDIR', '/tmp') + '/df-chrome', '--dump-dom',
                            BASE + '/ocr_check.html'], capture_output=True, text=True, timeout=120)
        check('F-11 browser OCR works from self-hosted files only (headless Chrome)', 'OCR:SYNTHETIC OCR TEST' in r.stdout,
              re.findall(r'<pre id="out">[^<]*', r.stdout))


def run_f04(g):
    req, check, client, login, HOME = g['req'], g['check'], g['client'], g['login'], g['HOME']
    anon, _ = client()
    st, h, b = req(anon, HOME + '/privacy.php')
    check('F-04 data protection notice readable without sign-in', st == 200 and 'Data protection notice' in b, st)
    check('F-04 notice marks undecided items as TODO(Brian)', 'TODO(Brian)' in b)
    st, h, b = req(anon, HOME + '/login.php')
    check('F-04 login page links the notice', 'privacy.php' in b)
    s, _ = client()
    login(s)
    for p in ('index.php', 'docforge_cite.php', 'docforge_redact.php', 'about.php'):
        st, h, b = req(s, HOME + '/' + p)
        check('F-04 %s links the notice' % p, st == 200 and 'privacy.php' in b, st)
    st, h, b = req(s, HOME + '/about.php')
    check('F-04 About no longer claims only-the-report-kept / never-leave-server', 'never leave the server' not in b and 'Only the report is kept' not in b and 'full extracted text' in b)
    st, h, b = req(s, HOME + '/docforge_redact.php')
    check('F-04 Redact page no longer says the document never leaves your machine', 'leaves your machine' not in b and 'uploaded to the DocForge server' in b)


def run_f09(g):
    req, check, client, login, HOME = g['req'], g['check'], g['client'], g['login'], g['HOME']
    import json
    s, _ = client()
    login(s)
    st, h, b = req(s, HOME + '/api/report.php?id=424242')
    st, h, b = req(s, HOME + '/view.php?id=424243')
    bad, _ = client()
    st, h, b = req(bad, HOME + '/login.php')
    req(bad, HOME + '/login.php', {'username': 'tester', 'password': 'wrong-password', 'csrf_token': g['csrf_from'](b)})
    r = g['sh_web']('cat /var/www/html/web/docforge/storage/logs/audit.log')
    lines = [json.loads(l) for l in r.stdout.splitlines() if l.strip().startswith('{')]
    def has(**kw):
        return any(all(str(e.get(k)) == str(v) for k, v in kw.items()) for e in lines)
    check('F-09 audit: successful login logged with user and IP', has(action='login', result='ok', user='tester') and all(e.get('ip') for e in lines if e.get('action') == 'login'))
    check('F-09 audit: failed login logged', has(action='login', result='fail'))
    check('F-09 audit: report view/API access logged with user and id', has(action='api.report', id='424242', user='tester') and has(action='page.view', id='424243'))
    check('F-09 audit: upload, download, delete and merge are logged', all(any(e.get('action') == a for e in lines) for a in ('api.upload', 'api.download', 'api.delete', 'api.merge')))
    check('F-09 audit: logout logged', has(action='logout', user='tester'))
    check('F-09 audit log holds no document content or file names', 'Synthetic' not in r.stdout and 'synthetic_a.md' not in r.stdout and 'harness-pass' not in r.stdout)


def run_f14(g):
    req, check, client, login, HOME = g['req'], g['check'], g['client'], g['login'], g['HOME']
    s, _ = client()
    login(s)
    st, h, b = req(s, HOME + '/index.php')
    csrf = g['csrf_from'](b)
    marker = 'Qwertyx Fictionalperson'
    st, j = g['upload'](s, csrf, 'synthetic_subject.md', g['FIXTURE'] + ('\nMeeting attended by %s (synthetic).\n' % marker).encode())
    state, rid = g['wait_job'](s, j.get('job_id', ''), j.get('dispatch_token', ''))
    r = g['sh_web']('php /var/www/html/web/docforge/app/bin/find-subject.php "%s"' % marker)
    check('F-14 find-subject lists the matching report (ids only, no text)', ('reports=1 ids=%s' % rid) in r.stdout and marker not in r.stdout, r.stdout + r.stderr)
    r = g['sh_web']('php /var/www/html/web/docforge/app/bin/find-subject.php "%s" --erase' % marker)
    check('F-14 erase refuses without --yes', r.returncode != 0)
    r = g['sh_web']('php /var/www/html/web/docforge/app/bin/find-subject.php "%s" --erase --yes' % marker)
    st, h, b = req(s, HOME + '/api/report.php?id=%s' % rid)
    r2 = g['sh_web']('ls /var/www/html/web/docforge/storage/reports/ | grep -c %s || true' % j.get('job_id', 'x'))
    check('F-14 erase removes report rows and files', 'erased' in r.stdout and st == 404 and r2.stdout.strip() == '0', (r.stdout, st, r2.stdout))


def run_f12(g):
    req, check, client, login, HOME = g['req'], g['check'], g['client'], g['login'], g['HOME']
    anon, _ = client()
    st, h, b = req(anon, HOME + '/login.php')
    ck = h.get('Set-Cookie', '')
    check('F-12 session cookie HttpOnly and SameSite=Strict', 'HttpOnly' in ck and 'SameSite=Strict' in ck, ck)
    r = g['sh_web']("php -r '$appRoot=1; require \"/var/www/html/web/docforge/app/core/bootstrap.php\";"
                    " $c=array(\"app\"=>array(\"force_https\"=>true));"
                    " echo df_https_redirect($c, array(\"SERVER_NAME\"=>\"df.example\",\"REQUEST_URI\"=>\"/x?y=1\")), \"|\";"
                    " echo var_export(df_https_redirect($c, array(\"HTTPS\"=>\"on\",\"SERVER_NAME\"=>\"df.example\")), true), \"|\";"
                    " echo var_export(df_https_redirect(array(\"app\"=>array(\"force_https\"=>false)), array(\"SERVER_NAME\"=>\"df.example\")), true);'")
    check('F-12 force_https redirects HTTP to HTTPS (and not when off / already HTTPS)', r.stdout.strip() == 'https://df.example/x?y=1|NULL|NULL', r.stdout + r.stderr)


def run_gp(g):
    req, check, client, HOME = g['req'], g['check'], g['client'], g['HOME']
    anon, _ = client()
    st, h, b = req(anon, HOME + '/login.php')
    hl = {k.lower(): v for k, v in h.items()}
    check('GP security headers present', hl.get('x-content-type-options') == 'nosniff' and hl.get('x-frame-options') == 'SAMEORIGIN'
          and 'referrer-policy' in hl and "frame-ancestors 'self'" in hl.get('content-security-policy', ''), hl)


def run_f06(g):
    check, REPO = g['check'], g['REPO']
    import subprocess
    env = dict(os.environ, FTP_HOST='ftp.invalid', FTP_USER='dummy', FTP_PASS='dummy', REMOTE_BASE='/dummy')
    r = subprocess.run(['python3', REPO + '/scripts/deploy-ftp.py', '--dry-run'], capture_output=True, text=True, env=env)
    files = r.stdout.splitlines()
    check('F-06 deploy dry-run works without connecting', r.returncode == 0 and files and files[-1].endswith('would be uploaded.'), r.stderr)
    check('F-06 deploy never sends config.local.php', not any('config.local.php' in f for f in files))
    check('F-06 deploy never sends storage data (only storage/.htaccess)', [f for f in files if f.startswith('storage/')] == ['storage/.htaccess'],
          [f for f in files if f.startswith('storage/')][:5])
    check('F-06 deploy never sends installers or .compliance', not any(f.endswith(('install.php', 'migrate-charset.php')) or '.compliance' in f for f in files))
    for f in ('deploy-ftp.py', 'deploy-files.py'):
        src = open(REPO + '/scripts/' + f).read()
        check('F-06 %s uses FTPS (FTP_TLS + prot_p, verified cert), no plain FTP' % f,
              'FTP_TLS(' in src and 'prot_p()' in src and 'create_default_context' in src and 'getpeercert' in src and 'FTP(' not in src.replace('FTP_TLS(', ''))
    r = subprocess.run(['python3', REPO + '/scripts/deploy-files.py', REPO + '/web/docforge/app/config/config.local.php'],
                       capture_output=True, text=True, env=env, timeout=60)
    check('F-06 deploy-files.py refuses config.local.php before connecting', 'Refusing' in r.stdout, r.stdout + r.stderr)
