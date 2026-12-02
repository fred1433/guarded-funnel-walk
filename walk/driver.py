"""One continuous guarded walk, driven step by step.

Usage: driver.py <work_dir> <profile: mobile|desktop>
Executes work_dir/cmd_<n>.py files in order (exec with page, guard, ctx, rec, out in scope) and
writes work_dir/res_<n>.txt. A file named STOP ends the walk. After every command the guard is
checked: if any measurement or write request completed on the wire, the walk aborts at once.
"""
import sys, os, time, json, traceback, pathlib
sys.path.insert(0, os.path.dirname(__file__))
from playwright.sync_api import sync_playwright
from guard import new_context

if len(sys.argv) != 3 or sys.argv[2] not in ('mobile', 'desktop'):
    sys.exit('usage: driver.py <work_dir> <mobile|desktop>')
work = pathlib.Path(sys.argv[1]); work.mkdir(parents=True, exist_ok=True)
profile = sys.argv[2]
rec = {'profile': profile, 'started_utc': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'steps': []}

with sync_playwright() as p:
    browser = p.chromium.launch()
    if profile == 'mobile':
        d = dict(p.devices['iPhone 13']); d.pop('default_browser_type', None)
        ctx, guard = new_context(browser, locale='en-GB', timezone_id='Europe/London', **d)
    else:
        ctx, guard = new_context(browser, locale='en-GB', timezone_id='Europe/London',
                                 viewport={'width': 1440, 'height': 900})
    page = ctx.new_page()
    console = []
    page.on('console', lambda m: console.append({'type': m.type, 'text': m.text[:300], 't': time.time()}))
    page.on('pageerror', lambda e: console.append({'type': 'pageerror', 'text': str(e)[:300], 't': time.time()}))
    rec['browser'] = f'Chromium {browser.version}'
    n = 1
    while True:
        if (work / 'STOP').exists():
            break
        f = work / f'cmd_{n}.py'
        if not f.exists():
            time.sleep(0.3); continue
        out = []
        try:
            exec(f.read_text(), {'page': page, 'guard': guard, 'ctx': ctx, 'rec': rec, 'out': out,
                                 'console': console, 'time': time, 'json': json, 'work': work})
        except Exception:
            out.append('ERROR ' + traceback.format_exc()[-1500:])
        leaks = guard.leaks()
        if leaks:
            out.append('LEAK DETECTED, walk aborted: ' + json.dumps(leaks[:5]))
        (work / f'res_{n}.txt').write_text('\n'.join(map(str, out)))
        n += 1
        if leaks:
            break
    rec['ended_utc'] = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    rec['guard'] = guard.summary()
    rec['console'] = console
    (work / 'record.json').write_text(json.dumps(rec, indent=1))
    (work / 'network.json').write_text(json.dumps(
        {'attempts': guard.attempts, 'finished': guard.finished, 'failed': guard.failed,
         'websockets': guard.websockets}, indent=1))
    browser.close()
(work / 'DONE').write_text('ok')
