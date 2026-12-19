#!/usr/bin/env python3
"""Upload DocForge to the deploy target over FTPS (explicit TLS, F-06).

Plain FTP is no longer used: the login and every file go over TLS with the
server certificate verified. Never uploaded: app/config/config.local.php,
storage/ contents (only storage/.htaccess), web installers, .compliance/.

    python3 scripts/deploy-ftp.py            # upload
    python3 scripts/deploy-ftp.py --dry-run  # list what would be sent, no connection
    python3 scripts/deploy-ftp.py --check    # TLS login test only, uploads nothing

Credentials are NEVER stored in this file. Provide them via environment
variables or a local, git-ignored `scripts/.deploy.env` (see
`scripts/.deploy.env.example`):

    FTP_HOST, FTP_USER, FTP_PASS, REMOTE_BASE
"""
import os
import ssl
import sys
from ftplib import FTP_TLS


def _load_env_file(path):
    """Load simple KEY=VALUE lines from a local env file into os.environ."""
    if not os.path.isfile(path):
        return
    with open(path, 'r') as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith('#') or '=' not in line:
                continue
            key, val = line.split('=', 1)
            os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


_load_env_file(os.path.join(os.path.dirname(__file__), '.deploy.env'))


def ftps_connect(host, user, password):
    """Explicit FTPS. The server certificate must verify against the system CA
    store, or match FTP_CERT_SHA256 (a fingerprint taken from the hosting panel,
    not from this connection) when the host uses a self-signed certificate.
    The pin is checked before the username or password is sent."""
    import hashlib
    pin = os.environ.get('FTP_CERT_SHA256', '').replace(':', '').strip().lower()
    ctx = ssl.create_default_context()
    if pin:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    ftp = FTP_TLS(host, context=ctx, timeout=60)
    ftp.auth()
    if pin:
        der = ftp.sock.getpeercert(binary_form=True)
        if hashlib.sha256(der).hexdigest() != pin:
            ftp.close()
            raise SystemExit('FTPS certificate does not match FTP_CERT_SHA256; not sending credentials.')
    ftp.login(user, password)
    ftp.prot_p()
    ftp.set_pasv(True)
    return ftp

FTP_HOST = os.environ.get('FTP_HOST')
FTP_USER = os.environ.get('FTP_USER')
FTP_PASS = os.environ.get('FTP_PASS')
REMOTE_BASE = os.environ.get('REMOTE_BASE')
LOCAL_BASE = os.path.join(os.path.dirname(__file__), '..', 'web', 'docforge')

if not all([FTP_HOST, FTP_USER, FTP_PASS, REMOTE_BASE]):
    print('Missing FTP credentials. Set FTP_HOST, FTP_USER, FTP_PASS and '
          'REMOTE_BASE via environment or scripts/.deploy.env', file=sys.stderr)
    sys.exit(1)

UPLOADS = [
    ('home', '.'),           # site root: index.php, api/, includes/
    ('app', 'app'),
    ('css', 'css'),
    ('js', 'js'),
    ('images', 'images'),
]

SKIP_DIRS = {'.git', '__pycache__', '.compliance'}
# Local secrets and server-side data are never uploaded (F-06).
NEVER_UPLOAD_REL = {'app/config/config.local.php'}
# storage/ holds server data (reports, uploads, logs): only its deny rule is sent.
EXTRA_FILES = [('storage/.htaccess', 'storage/.htaccess')]
SKIP_FILES = {'.DS_Store'}
# Web installers must never be deployed (F-03). Use app/bin/install-schema.php over CLI.
NEVER_DEPLOY = {'install.php', 'migrate-charset.php'}


def ensure_dir(ftp, path):
    parts = [p for p in path.split('/') if p]
    cur = ''
    for p in parts:
        cur += '/' + p
        try:
            ftp.cwd(cur)
        except Exception:
            try:
                ftp.mkd(cur)
            except Exception:
                pass


def connect():
    """Explicit FTPS with certificate verification; data channel protected."""
    return ftps_connect(FTP_HOST, FTP_USER, FTP_PASS)


def plan(local_base):
    """Yield (local_file, remote_rel) for everything that would be uploaded."""
    for local_sub, remote_sub in UPLOADS:
        src = os.path.join(local_base, local_sub)
        if not os.path.isdir(src):
            continue
        for root, dirs, files in os.walk(src):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            rel = os.path.relpath(root, src)
            for name in files:
                if name in SKIP_FILES or name in NEVER_DEPLOY:
                    continue
                lrel = os.path.relpath(os.path.join(root, name), local_base).replace('\\', '/')
                if lrel in NEVER_UPLOAD_REL:
                    continue
                rrel = (remote_sub + '/' if remote_sub != '.' else '') + \
                    ('' if rel == '.' else rel.replace('\\', '/') + '/') + name
                yield os.path.join(root, name), rrel
    for lrel, rrel in EXTRA_FILES:
        if os.path.isfile(os.path.join(local_base, lrel)):
            yield os.path.join(local_base, lrel), rrel


def main():
    local_base = os.path.abspath(LOCAL_BASE)
    if not os.path.isdir(local_base):
        print('Missing:', local_base, file=sys.stderr)
        sys.exit(1)

    if '--dry-run' in sys.argv:
        n = 0
        for _, rrel in plan(local_base):
            print(rrel)
            n += 1
        print('%d files would be uploaded.' % n)
        return

    print('Connecting (FTPS) ...')
    ftp = connect()
    if '--check' in sys.argv:
        ftp.cwd(REMOTE_BASE)
        print('TLS login OK; data channel protected.')
        ftp.quit()
        return
    ensure_dir(ftp, REMOTE_BASE)
    total = 0
    for local_file, rrel in plan(local_base):
        remote_file = REMOTE_BASE + '/' + rrel
        ensure_dir(ftp, os.path.dirname(remote_file))
        with open(local_file, 'rb') as f:
            ftp.storbinary('STOR ' + remote_file, f)
        total += 1
        if total % 50 == 0:
            print('  uploaded %d files...' % total, flush=True)
    ftp.quit()
    print('Done. %d files uploaded.' % total)


if __name__ == '__main__':
    main()
