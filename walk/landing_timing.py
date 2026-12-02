"""Three cold loads of the Funding Fred UK landing page, guarded, no click, no scroll.
Writes evidence/landing_timing.json. Usage: landing_timing.py <out.json>"""
import sys, os, json, time, statistics
sys.path.insert(0, os.path.dirname(__file__))
from playwright.sync_api import sync_playwright
from guard import new_context

if len(sys.argv) != 2:
    sys.exit('usage: landing_timing.py <out.json>  (loads their public landing page three times, guarded)')
URL = 'https://fundingfred.com/business-loans'
runs = []
with sync_playwright() as p:
    b = p.chromium.launch()
    d = dict(p.devices['iPhone 13']); d.pop('default_browser_type', None)
    for i in range(3):
        ctx, guard = new_context(b, locale='en-GB', timezone_id='Europe/London', **d)
        pg = ctx.new_page()
        resp = pg.goto(URL, wait_until='load')
        pg.wait_for_timeout(2500)
        m = pg.evaluate("""() => {
          const nav = performance.getEntriesByType('navigation')[0];
          const fcp = performance.getEntriesByName('first-contentful-paint')[0];
          const res = performance.getEntriesByType('resource');
          const bytes = (nav ? nav.transferSize : 0) + res.reduce((a, r) => a + (r.transferSize || 0), 0);
          const banner = [...document.querySelectorAll('button')].some(b => /Accept all cookies/.test(b.innerText));
          return {fcp_ms: fcp ? Math.round(fcp.startTime) : null, dcl_ms: Math.round(nav.domContentLoadedEventEnd),
                  load_ms: Math.round(nav.loadEventEnd), transfer_kb: Math.round(bytes / 1024), banner_shown: banner};
        }""")
        m.update({'status': resp.status, 'final_url': pg.url, 'guard': guard.summary(), 'leaks': guard.leaks()})
        runs.append(m)
        ctx.close()
    browser_version = b.version
    b.close()

def mr(k):
    v = [r[k] for r in runs if r[k] is not None]
    return {'median': statistics.median(v), 'min': min(v), 'max': max(v)}

out = {'url': URL, 'date_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
       'browser': f'Chromium {browser_version}, iPhone 13 emulation (390x664 CSS px)',
       'cache': 'cold, new context per run', 'network': 'no throttling, fibre, France', 'trials': len(runs),
       'fcp_ms': mr('fcp_ms'), 'dcl_ms': mr('dcl_ms'), 'transfer_kb': mr('transfer_kb'), 'runs': runs}
json.dump(out, open(sys.argv[1], 'w'), indent=1)
print(json.dumps({k: out[k] for k in ('fcp_ms', 'dcl_ms', 'transfer_kb')}),
      'leaks', sum(len(r['leaks']) for r in runs), 'blocked', [r['guard']['blocked'] for r in runs])
