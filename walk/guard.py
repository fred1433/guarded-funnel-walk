"""Network guard installed on every Playwright context BEFORE any page of theirs is opened.

Policy: default deny.
  * Only GET/HEAD requests may leave the browser. Every POST/PUT/PATCH/DELETE (fetch, XHR,
    sendBeacon, form, server action) is aborted, whatever the host.
  * Only first-party hosts listed in FIRST_PARTY may be reached. Any other host (pixels, tag
    managers, analytics, session replay, ad networks, CDNs) is aborted.
  * On first-party hosts, every /api/ path is aborted (funnel events, server pageviews that relay
    to conversion APIs, application-started, consent records, experiment assignment), and so is
    any path that looks like a collector (collect, track, pixel, beacon, ingest, insights, events).
  * Service workers are blocked at context creation, so nothing bypasses page routing.
  * Redirects: Playwright calls the route handler only for the first URL of a redirect chain, and
    the browser follows the rest unchecked. So an allowed request is not continued: the guard
    fetches it itself without following redirects, checks every Location against the same rules,
    stops the chain at the first forbidden hop, and serves the final response at the first URL.
    Any request the browser still makes as a redirect is recorded and fails the walk (leaks()).

Every request the page attempts is recorded with the decision taken, and every request that
actually completed on the wire is recorded separately (requestfinished). The tests compare both.
"""
import re, time
from urllib.parse import urlsplit, urljoin

MAX_HOPS = 10

FIRST_PARTY = {'fundingfred.com', 'www.fundingfred.com'}
ALLOWED_METHODS = {'GET', 'HEAD'}
BLOCKED_FIRST_PARTY_PATH = re.compile(
    r'^/(api|_vercel|ingest|monitoring)(/|$)|'
    r'(^|/)(collect|track|tracking|pixel|beacon|ingest|insights|events?|analytics|telemetry|tr|g/collect)(/|$|\?)|'
    r'(gtm|gtag|fbevents|uet|clarity|posthog|tiktok|reddit|taboola|hotjar|segment|analytics|pixel)[^/]*\.js$',
    re.I)
# Tracker-style query strings on first-party non-document requests (self-hosted pixels).
TRACKER_QUERY = re.compile(r'(^|&)(tid|ev|en|cid|_p|fbp|ttclid|msclkid|rdt_uuid)=', re.I)
# Destinations whose requests must never complete. Used by the tests as an independent check:
# a request matching one of these that reaches `requestfinished` fails the walk.
MEASUREMENT = re.compile(
    r'/api/|googletagmanager|google-analytics|doubleclick|googleadservices|gstatic\.com/.*conversion|'
    r'facebook\.(com|net)|fbevents|tiktok|reddit|redditstatic|bing\.com|bat\.bing|clarity\.ms|'
    r'posthog|taboola|hotjar|segment\.(io|com)|mixpanel|amplitude|sentry|doubleverify|linkedin|'
    r'twitter|t\.co/|snapchat|pinterest|/collect|/track|/pixel|/beacon|/ingest|/insights',
    re.I)


def decide(method, url, first_party=FIRST_PARTY, resource_type='other'):
    """Return (allowed, reason). Pure function, unit-tested."""
    parts = urlsplit(url)
    if parts.scheme in ('data', 'blob'):
        return True, 'inline'
    if method.upper() not in ALLOWED_METHODS:
        return False, f'method {method.upper()}'
    host = (parts.hostname or '').lower()
    if host not in first_party:
        return False, f'third party {host}'
    if BLOCKED_FIRST_PARTY_PATH.search(parts.path or '/'):
        return False, f'first-party collector {parts.path}'
    if resource_type != 'document' and TRACKER_QUERY.search(parts.query or ''):
        return False, f'first-party collector {parts.path}'
    return True, 'first-party GET'


class Guard:
    def __init__(self, first_party=FIRST_PARTY):
        self.first_party = set(first_party)
        self.attempts = []     # every request the page tried: url, method, type, allowed, reason
        self.finished = []     # every request that completed on the wire
        self.failed = []
        self.websockets = []
        self.redirected = []   # requests the browser made as a redirect (should stay empty)

    def install(self, context):
        context.route('**/*', self._route)
        context.on('requestfinished', lambda r: self.finished.append(
            {'url': r.url, 'method': r.method, 'type': r.resource_type, 't': time.time()}))
        context.on('requestfailed', lambda r: self.failed.append(
            {'url': r.url, 'method': r.method, 'type': r.resource_type, 'error': r.failure}))
        context.on('request', self._on_request)
        context.on('page', lambda p: p.on('websocket', lambda ws: self.websockets.append(ws.url)))
        try:  # Playwright >= 1.48: close every websocket before it connects
            context.route_web_socket(re.compile('.*'), lambda ws: ws.close())
        except AttributeError:
            pass
        return self

    def _on_request(self, req):
        if req.redirected_from is not None:
            ok, reason = decide(req.method, req.url, self.first_party, req.resource_type)
            self.redirected.append({'url': req.url, 'from': req.redirected_from.url, 'method': req.method,
                                    'allowed': ok, 'reason': reason})

    def _route(self, route):
        req = route.request
        ok, reason = decide(req.method, req.url, self.first_party, req.resource_type)
        self.attempts.append({'url': req.url, 'method': req.method, 'type': req.resource_type,
                              'allowed': ok, 'reason': reason, 't': time.time()})
        if not ok:
            route.abort('blockedbyclient')
            return
        url = req.url
        try:
            for _ in range(MAX_HOPS):
                resp = route.fetch(url=url, max_redirects=0)
                loc = resp.headers.get('location')
                if 300 <= resp.status < 400 and loc:
                    nxt = urljoin(url, loc)
                    ok, reason = decide(req.method, nxt, self.first_party, req.resource_type)
                    self.attempts.append({'url': nxt, 'method': req.method, 'type': req.resource_type,
                                          'allowed': ok, 'reason': 'redirect: ' + reason, 'redirect_from': url,
                                          't': time.time()})
                    if not ok:
                        route.abort('blockedbyclient')
                        return
                    url = nxt
                    continue
                route.fulfill(response=resp)
                return
            route.abort('failed')  # too many hops
        except Exception:  # network error, page closed: never let the request through unchecked
            try:
                route.abort('failed')
            except Exception:
                pass

    def leaks(self):
        """Requests that completed and match a measurement destination or a write method."""
        out = []
        for r in self.finished:
            if r['url'].startswith(('data:', 'blob:')):
                continue
            if MEASUREMENT.search(r['url']) or r['method'] not in ALLOWED_METHODS:
                out.append(r)
            elif (urlsplit(r['url']).hostname or '') not in self.first_party:
                out.append(r)
        out += [r for r in self.redirected if not r['allowed'] or MEASUREMENT.search(r['url'])]
        return out

    def summary(self):
        blocked = [a for a in self.attempts if not a['allowed']]
        by_reason = {}
        for a in blocked:
            key = a['reason'].split(' ')[0] + ' ' + (a['reason'].split(' ')[1] if ' ' in a['reason'] else '')
            if a['reason'].startswith('third party'):
                key = a['reason']
            elif a['reason'].startswith('first-party collector'):
                key = 'first-party collector ' + re.sub(r'/[0-9a-f-]{8,}.*', '/…', urlsplit(a['url']).path)
            elif a['reason'].startswith('method'):
                key = a['reason'] + ' ' + urlsplit(a['url']).path
            by_reason[key] = by_reason.get(key, 0) + 1
        return {'attempted': len(self.attempts), 'blocked': len(blocked),
                'redirects_by_browser': len(self.redirected),
                'completed_on_wire': len(self.finished), 'leaks': len(self.leaks()),
                'websockets_opened': len(self.websockets), 'blocked_by_reason': by_reason}


def new_context(browser, first_party=FIRST_PARTY, **kw):
    ctx = browser.new_context(service_workers='block', **kw)
    guard = Guard(first_party).install(ctx)
    return ctx, guard
