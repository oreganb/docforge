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



