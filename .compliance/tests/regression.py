#!/usr/bin/env python3
"""DocForge regression suite (local Docker harness only).

Runs against the throwaway stack in .compliance/docker (127.0.0.1:18200).
Never point this at production. Uses only synthetic fixtures.

Usage: /usr/bin/python3 .compliance/tests/regression.py [--out FILE]
"""
import http.cookiejar
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = os.environ.get('DF_BASE', 'http://127.0.0.1:18200')
HOME = BASE + '/web/docforge/home'
COMPOSE = ['docker', 'compose', '-p', 'repair_docforge']
USER = 'tester'
PASS = 'harness-pass'      # dummy credential of the local harness only
WORKER_TOKEN = 'dummy-local-worker-token'
HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))

results = []


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def client():
    jar = http.cookiejar.CookieJar()
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect()), jar


def req(opener, url, data=None, headers=None, method=None):
    headers = dict(headers or {})
    if isinstance(data, dict):
        data = urllib.parse.urlencode(data, doseq=True).encode()
        headers.setdefault('Content-Type', 'application/x-www-form-urlencoded')
    r = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        resp = opener.open(r, timeout=60)
        return resp.status, dict(resp.headers), resp.read().decode('utf-8', 'replace')
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode('utf-8', 'replace')


def multipart(fields, files):
    boundary = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (boundary, k, v)).encode())
    for k, (name, content, ctype) in files:
        out.append(('--%s\r\nContent-Disposition: form-data; name="%s"; filename="%s"\r\nContent-Type: %s\r\n\r\n'
                    % (boundary, k, name, ctype)).encode() + content + b'\r\n')
    out.append(('--%s--\r\n' % boundary).encode())
    return b''.join(out), {'Content-Type': 'multipart/form-data; boundary=' + boundary}


def check(name, cond, detail=''):
    results.append({'test': name, 'pass': bool(cond), 'detail': detail if not cond else ''})
    print(('PASS ' if cond else 'FAIL ') + name + ('' if cond else '  -- ' + str(detail)[:200]))


def csrf_from(html):
    m = re.search(r'name="csrf_token"[^>]*value="([0-9a-f]+)"', html) or \
        re.search(r'value="([0-9a-f]{64})"', html)
    return m.group(1) if m else ''


def login(opener):
    """Log in when the app has an auth layer (F-02). No-op on the baseline."""
    st, h, body = req(opener, HOME + '/login.php')
    if st == 404:
        return False
    tok = csrf_from(body)
    st, h, body = req(opener, HOME + '/login.php', {'username': USER, 'password': PASS, 'csrf_token': tok})
    return st in (302, 303)


AUTH = None  # set in main(): True when login.php exists


# Synthetic fixture: invented text, no real person or document.
FIXTURE = ("# Synthetic Test Report\n\n## Introduction\n\n"
           "Heat pumps in district heating networks can raise efficiency. "
           "This synthetic paragraph exists only to exercise the parser. "
           "District heating networks distribute thermal energy from a central plant. "
           "Thermal storage smooths demand peaks across the day.\n\n"
           "## Method\n\nWe compared three synthetic configurations of district heating "
           "with heat pumps and thermal storage. Results are invented.\n\n"
           "## References\n\n1. Example, A. (2020). A synthetic reference. Journal of Tests, 1(1), 1-2. "
           "doi:10.0000/synthetic.1\n").encode()


def wait_job(opener, job_id, token):
    req(opener, HOME + '/api/process.php?' + urllib.parse.urlencode({'job_id': job_id, 'token': token}))
    state = ''
    report_id = None
    for _ in range(60):
        st, h, body = req(opener, HOME + '/api/job.php?id=' + job_id)
        try:
            j = json.loads(body)
        except ValueError:
            j = {}
        state = j.get('state', '')
        report_id = j.get('report_id')
        if state in ('complete', 'failed'):
            break
        time.sleep(1)
    return state, report_id


def upload(opener, csrf, name, content):
    body, hdr = multipart({'csrf_token': csrf}, [('file', (name, content, 'text/markdown'))])
    st, h, b = req(opener, HOME + '/api/upload.php', body, hdr)
    try:
        return st, json.loads(b)
    except ValueError:
        return st, {'raw': b[:200]}


def main():
    global AUTH
    out = None
    if '--out' in sys.argv:
        out = sys.argv[sys.argv.index('--out') + 1]

    anon, _ = client()
    AUTH = req(anon, HOME + '/login.php')[0] != 404

    # ---- static / lint ----
    lint = subprocess.run(COMPOSE + ['exec', '-T', 'web', 'sh', '-c',
                                     'cd /var/www/html/web/docforge && find home app -name "*.php" -not -path "app/vendor/*" -not -path "home/app/vendor/*" '
                                     '-exec php -l {} \\; | grep -v "^No syntax errors" || true'],
                          capture_output=True, text=True, cwd=os.path.join(REPO, '.compliance', 'docker'))
    check('php -l: all app PHP files parse (PHP 7.4)', lint.returncode == 0 and lint.stdout.strip() == '', lint.stdout + lint.stderr)

    # ---- root ----
    st, h, b = req(anon, BASE + '/')
    check('GET / redirects to app home', st == 302 and 'web/docforge/home/index.php' in h.get('Location', ''), st)

    # ---- authenticated session for the functional checks ----
    s, _ = client()
    if AUTH:
        check('login with harness account succeeds', login(s))

    pages = [('index.php', 'Drag &amp; drop a file'), ('about.php', 'DocForge'), ('library.php', 'Library'),
             ('docforge_cite.php', 'Cite'), ('docforge_redact.php', 'Redact')]
    csrf = ''
    for p, needle in pages:
        st, h, b = req(s, HOME + '/' + p)
        check('page %s returns 200 with key content' % p, st == 200 and needle in b, st)
        if p == 'index.php':
            csrf = csrf_from(b)
    check('index.php issues a CSRF token', len(csrf) == 64)

    st, h, b = req(s, HOME + '/view.php?id=999999')
    check('view.php unknown id -> 404', st == 404, st)
    st, h, b = req(s, HOME + '/api/library.php')
    check('api/library.php -> 200 JSON', st == 200 and b.strip().startswith('{'), st)
    st, h, b = req(s, HOME + '/api/report.php?id=999999')
    check('api/report.php unknown id -> 404', st == 404, st)
    st, h, b = req(s, HOME + '/api/download.php')
    check('api/download.php no id -> 400', st == 400, st)
    st, h, b = req(s, HOME + '/api/job.php?id=bad')
    check('api/job.php bad id -> 400', st == 400, st)
    st, h, b = req(s, HOME + '/api/upload.php')
    check('api/upload.php GET -> 405', st == 405, st)
    st, h, b = req(s, HOME + '/api/delete.php', {'id': '1', 'csrf_token': 'x'})
    check('api/delete.php bad CSRF -> 403', st == 403, st)
    st, h, b = req(s, HOME + '/api/process.php?job_id=01ARZ3NDEKTSV4RRFFQ69G5FAV&token=wrong')
    check('api/process.php wrong token -> 403', st == 403, st)

    # ---- denied paths (.htaccess) ----
    for p in ('/web/docforge/app/config/config.php', '/web/docforge/app/config/schema.sql',
              '/web/docforge/storage/logs/docforge.log'):
        st, h, b = req(anon, BASE + p)
        check('denied path %s -> 403/404' % p, st in (403, 404), st)

    # ---- setup scripts ----
    for p in ('install.php', 'migrate-charset.php'):
        st, h, b = req(anon, HOME + '/' + p)
        check('%s without key is not usable (403/404)' % p, st in (403, 404), st)

    # ---- end-to-end core journey: upload -> process -> library -> view -> download -> merge -> delete ----
    st, j = upload(s, csrf, 'synthetic_a.md', FIXTURE)
    check('E2E upload accepted', st == 200 and j.get('ok') and j.get('job_id'), j)
    ra = rb = None
    if j.get('job_id'):
        state, ra = wait_job(s, j['job_id'], j.get('dispatch_token', ''))
        check('E2E job completes with report', state == 'complete' and ra, state)
    st, j2 = upload(s, csrf, 'synthetic_b.md', FIXTURE + b'\nExtra synthetic line for a distinct fingerprint.\n')
    if j2.get('job_id'):
        state, rb = wait_job(s, j2['job_id'], j2.get('dispatch_token', ''))
        check('E2E second job completes', state == 'complete' and rb, state)
    if ra:
        st, h, b = req(s, HOME + '/api/library.php')
        check('E2E library lists the report', st == 200 and 'Synthetic' in b, st)
        st, h, b = req(s, HOME + '/api/report.php?id=%s' % ra)
        check('E2E api/report.php -> 200', st == 200, st)
        st, h, b = req(s, HOME + '/view.php?id=%s' % ra)
        check('E2E view.php -> 200 with content', st == 200 and 'Synthetic' in b, st)
        st, h, b = req(s, HOME + '/api/download.php?id=%s&fmt=md' % ra)
        check('E2E download md -> 200', st == 200 and 'Synthetic' in b, st)
        st, h, b = req(s, HOME + '/api/download.php?id=%s&fmt=json' % ra)
        check('E2E download json -> 200', st == 200 and b.strip().startswith('{'), st)
    if ra and rb:
        st, h, b = req(s, HOME + '/api/merge.php', {'csrf_token': csrf, 'ids[]': [str(ra), str(rb)]})
        check('E2E merge two reports -> 200', st == 200 and len(b) > 100, st)
    for rid in (ra, rb):
        if rid:
            st, h, b = req(s, HOME + '/api/delete.php', {'id': str(rid), 'csrf_token': csrf})
            check('E2E delete report %s -> 200' % rid, st == 200 and '"ok":true' in b.replace(' ', ''), st)
    if ra:
        st, h, b = req(s, HOME + '/api/report.php?id=%s' % ra)
        check('E2E deleted report now 404', st == 404, st)

    # ---- Forge Cite ----
    body, hdr = multipart({'csrf_token': csrf}, [('working', ('w.md', FIXTURE, 'text/markdown')),
                                                 ('references[]', ('r.md', FIXTURE, 'text/markdown'))])
    st, h, b = req(s, HOME + '/api/cite_run.php', body, hdr)
    check('Forge Cite run -> 200 ok', st == 200 and '"ok":true' in b.replace(' ', ''), (st, b[:150]))

    # ---- Forge Redact (synthetic PII only) ----
    synthetic_pii = b'Contact: test.person@example.com, phone 021 000 0000. IBAN IE29AIBK93115212345678.'
    body, hdr = multipart({'csrf_token': csrf, 'mode': 'mask', 'retain_map': '0'},
                          [('document', ('pii.txt', synthetic_pii, 'text/plain'))])
    st, h, b = req(s, HOME + '/api/redact_run.php', body, hdr)
    check('Forge Redact mask run -> 200, email removed', st == 200 and 'test.person@example.com' not in b, st)
    body, hdr = multipart({'csrf_token': csrf, 'mode': 'token', 'retain_map': '1'},
                          [('document', ('pii.txt', synthetic_pii, 'text/plain'))])
    st, h, b = req(s, HOME + '/api/redact_run.php', body, hdr)
    check('Forge Redact token run -> 200', st == 200 and '"ok":true' in b.replace(' ', ''), st)

    # ---- CLI entry points ----
    cli = subprocess.run(COMPOSE + ['exec', '-T', '-u', 'www-data', 'web', 'php',
                                    '/var/www/html/web/docforge/app/bin/sweep-uploads.php'],
                         capture_output=True, text=True, cwd=os.path.join(REPO, '.compliance', 'docker'))
    check('CLI sweep-uploads.php runs', cli.returncode == 0 and 'complete' in cli.stdout.lower(), cli.stdout + cli.stderr)

    # ---- compliance checks (added per finding; see compliance.py) ----
    try:
        sys.path.insert(0, HERE)
        import compliance
        compliance.run(globals())
    except ImportError:
        pass

    passed = sum(1 for r in results if r['pass'])
    print('\n%d/%d passed' % (passed, len(results)))
    if out:
        with open(out, 'w') as f:
            json.dump({'when': time.strftime('%Y-%m-%d %H:%M:%S'), 'auth_mode': AUTH,
                       'passed': passed, 'total': len(results), 'results': results}, f, indent=1)
    sys.exit(0 if passed == len(results) else 1)


if __name__ == '__main__':
    main()
