#!/usr/bin/env python3
"""Targeted FTPS upload of specific files (avoids re-uploading vendor/).

Explicit TLS with certificate verification (F-06). Refuses local secrets,
storage/ data and web installers.

Usage: python3 scripts/deploy-files.py <local_path> [<local_path> ...]
Local paths are relative to the repo root and must live under web/docforge/.
Remote destination mirrors the deploy-ftp.py layout (home -> site root).
Credentials come from env or scripts/.deploy.env (never committed).
"""
import os
import ssl
import sys
from ftplib import FTP_TLS


def _load_env_file(path):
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
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
WEB_ROOT = os.path.join(REPO_ROOT, 'web', 'docforge')

if not all([FTP_HOST, FTP_USER, FTP_PASS, REMOTE_BASE]):
    print('Missing FTP credentials (FTP_HOST, FTP_USER, FTP_PASS, REMOTE_BASE).',
          file=sys.stderr)
    sys.exit(1)


def remote_for(local_path):
    """Map a local web/docforge/... path to its remote path."""
    rel = os.path.relpath(os.path.abspath(local_path), WEB_ROOT).replace('\\', '/')
    # home/* lands at the site root; everything else keeps its subtree.
    if rel.startswith('home/'):
        rel = rel[len('home/'):]
    return REMOTE_BASE + '/' + rel


def ensure_dir(ftp, path):
    cur = ''
    for p in [p for p in path.split('/') if p]:
        cur += '/' + p
        try:
            ftp.cwd(cur)
        except Exception:
            try:
                ftp.mkd(cur)
            except Exception:
                pass


def allowed(local):
    """Return True if a file may be deployed; print the reason when not."""
    if not os.path.isfile(local):
        print('Skip missing:', local)
        return False
    if os.path.basename(local) in ('install.php', 'migrate-charset.php'):
        print('Refusing to deploy web installer (F-03):', local)
        return False
    rel = os.path.relpath(os.path.abspath(local), WEB_ROOT).replace('\\', '/')
    if rel == 'app/config/config.local.php' or rel.startswith('../') or \
            (rel.startswith('storage/') and rel != 'storage/.htaccess'):
        print('Refusing to deploy local config, storage data or files outside web/docforge (F-06):', local)
        return False
    return True


def main():
    files = [f for f in sys.argv[1:] if not f.startswith('--')]
    if not files:
        print('No files given.', file=sys.stderr)
        sys.exit(1)
    files = [f for f in files if allowed(f)]
    if not files:
        print('Nothing to upload.')
        return
    if '--dry-run' in sys.argv:
        for local in files:
            print(local, '->', remote_for(local))
        return

    print('Connecting (FTPS) ...')
    ftp = ftps_connect(FTP_HOST, FTP_USER, FTP_PASS)

    for local in files:
        remote = remote_for(local)
        ensure_dir(ftp, os.path.dirname(remote))
        with open(local, 'rb') as f:
            ftp.storbinary('STOR ' + remote, f)
        print('  ->', remote)

    ftp.quit()
    print('Done. %d file(s) uploaded.' % len(files))


if __name__ == '__main__':
    main()
