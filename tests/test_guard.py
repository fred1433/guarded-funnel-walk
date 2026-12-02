"""Proves the network guard stops measurement and conversion calls before they leave the browser.

A canary HTTP server on 127.0.0.1 stands in for their origin and counts every hit it receives.
A test page fires every kind of call a funnel uses to measure or convert: fetch POST, XHR POST,
sendBeacon, a 1x1 pixel, a tag-manager script, a form submit, a GET collector, a third-party
pixel. With the guard, the canary must receive only the static control file. Without the guard
(negative control), the same page must reach the canary, which shows the test can fail.

Run: venv python -m pytest tests/test_guard.py -q   (no network beyond 127.0.0.1)
"""
import sys, threading, http.server, socketserver, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'walk'))
import pytest
from playwright.sync_api import sync_playwright
from guard import decide, Guard, MEASUREMENT

HITS = []

class Canary(http.server.BaseHTTPRequestHandler):
    def _hit(self):
        HITS.append((self.command, self.path))
        body, ctype = b'', 'text/plain'
        # Redirect chains: an allowed-looking static URL that bounces to a collector.
        hops = {'/static/r.png': '/static/hop.png', '/static/hop.png': '/api/funnel-events?via=redirect-chain',
                '/static/r2': '/collect?via=redirect', '/static/ok-redirect.css': '/static/control2.css'}
        if self.path in hops:
            self.send_response(302); self.send_header('Location', hops[self.path])
            self.send_header('Content-Length', '0'); self.end_headers()
            return
        if self.path.endswith('.css'):
            body, ctype = b'body{}', 'text/css'
        elif self.path.startswith('/__guard_selftest'):
            body, ctype = page_html(self.server.server_address[1], 'third' in self.path).encode(), 'text/html'
        self.send_response(200); self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body))); self.end_headers()
        self.wfile.write(body)
    do_GET = do_POST = do_PUT = do_HEAD = _hit
    def log_message(self, *a):
        pass


@pytest.fixture(scope='module')
def canary():
    srv = socketserver.TCPServer(('127.0.0.1', 0), Canary)
    th = threading.Thread(target=srv.serve_forever, daemon=True); th.start()
    yield srv.server_address[1]
    srv.shutdown(); srv.server_close()


def page_html(port, third_party):
    o = f'http://127.0.0.1:{port}'
    t = '' if third_party else '// '
    html = f"""<!doctype html><html><head>
<link rel="stylesheet" href="{o}/static/control.css">
<link rel="stylesheet" href="{o}/static/ok-redirect.css">
<script src="{o}/gtm.js?id=GTM-TEST"></script>
<!--3P<script src="https://www.googletagmanager.com/gtm.js?id=GTM-TEST"></script>3P-->
</head><body>
<img src="{o}/tr?ev=PageView" width=1 height=1>
<img src="{o}/static/r.png" width=1 height=1>
<!--3P<img src="https://www.facebook.com/tr?id=1&ev=PageView" width=1 height=1>3P-->
<form id=f method=post action="{o}/api/application-started"><input name=x value=1></form>
<script>
fetch('{o}/api/funnel-events', {{method:'POST', body:'{{"event":"step_entered"}}'}}).catch(()=>{{}});
fetch('{o}/api/server-pageview', {{method:'POST', body:'{{}}'}}).catch(()=>{{}});
fetch('{o}/api/experiments/assign', {{method:'POST'}}).catch(()=>{{}});
fetch('{o}/api/consent').catch(()=>{{}});
fetch('{o}/collect?v=2&tid=G-TEST').catch(()=>{{}});
fetch('{o}/static/r2').catch(()=>{{}});
{t}fetch('https://eu.i.posthog.com/e/', {{method:'POST', body:'x'}}).catch(()=>{{}});
{t}fetch('https://analytics.tiktok.com/api/v2/pixel', {{method:'POST'}}).catch(()=>{{}});
var x = new XMLHttpRequest(); x.open('POST', '{o}/api/application-started'); x.send('{{}}');
navigator.sendBeacon('{o}/api/funnel-events', 'beacon');
{t}navigator.sendBeacon('https://bat.bing.com/action/0', 'beacon');
setTimeout(() => document.getElementById('f').submit(), 800);
</script></body></html>"""
    # Third-party destinations are only written into the guarded run, so the unguarded negative
    # control never sends anything off this machine.
    return html.replace('<!--3P', '').replace('3P-->', '') if third_party else html


def run_page(port, guarded):
    HITS.clear()
    with sync_playwright() as p:
        b = p.chromium.launch()
        ctx = b.new_context(service_workers='block')
        g = Guard(first_party={'127.0.0.1'})
        if guarded:
            g.install(ctx)
        # The canary plays their origin: it serves the test page and counts every hit.
        pg = ctx.new_page()
        pg.goto(f'http://127.0.0.1:{port}/__guard_selftest' + ('?third' if guarded else ''))
        pg.wait_for_timeout(1500)
        b.close()
    return list(HITS), g


def test_decide_rules():
    assert decide('POST', 'https://fundingfred.com/business-loans')[0] is False
    assert decide('GET', 'https://fundingfred.com/api/server-pageview')[0] is False
    assert decide('GET', 'https://fundingfred.com/api/experiments/assign')[0] is False
    assert decide('GET', 'https://www.googletagmanager.com/gtm.js')[0] is False
    assert decide('GET', 'https://connect.facebook.net/en_US/fbevents.js')[0] is False
    assert decide('GET', 'https://fundingfred.com/collect?v=2')[0] is False
    assert decide('GET', 'https://fundingfred.com/_next/static/chunks/a.js')[0] is True
    assert decide('GET', 'https://fundingfred.com/business-loans', resource_type='document')[0] is True
    assert decide('GET', 'https://fundingfred.com/scripts/gtm.js')[0] is False
    assert decide('GET', 'https://fundingfred.com/g?tid=G-1&en=page_view')[0] is False
    assert decide('GET', 'https://fundingfred.com/business-loans?gclid=abc', resource_type='document')[0] is True


def test_guard_blocks_every_measurement_call(canary):
    hits, g = run_page(canary, guarded=True)
    # Only the page itself and the static control file may reach the origin.
    # Only the page itself, the static control files and the first, allowed hops of the redirect
    # chains may reach the origin; the collectors at the end of the chains must not.
    assert sorted(p.split('?')[0] for _, p in hits) == ['/__guard_selftest', '/static/control.css', '/static/control2.css',
        '/static/hop.png', '/static/ok-redirect.css', '/static/r.png', '/static/r2'], hits
    assert not any('via=redirect' in p for _, p in hits), hits
    assert any(a.get('redirect_from') and not a['allowed'] for a in g.attempts)
    assert g.redirected == []
    assert g.leaks() == []
    assert not any(MEASUREMENT.search(f['url']) for f in g.finished)
    blocked = {a['url'].split('?')[0] for a in g.attempts if not a['allowed']}
    for path in ('/api/funnel-events', '/api/server-pageview', '/api/experiments/assign',
                 '/api/consent', '/api/application-started', '/collect', '/tr', '/gtm.js'):
        assert any(u.endswith(path) for u in blocked), path
    assert any('facebook.com/tr' in u for u in blocked)
    assert any('posthog' in u for u in blocked)
    assert any('bat.bing.com' in u for u in blocked)


def test_negative_control_without_guard_reaches_origin(canary):
    hits, _ = run_page(canary, guarded=False)
    paths = {p.split('?')[0] for _, p in hits}
    assert '/api/funnel-events' in paths and '/api/server-pageview' in paths, hits
    # Without the guard, the redirect chains do reach the collectors: the redirect check can fail.
    assert any('via=redirect-chain' in p for _, p in hits) and any('via=redirect' in p and '/collect' in p for _, p in hits), hits
