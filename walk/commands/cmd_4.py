POLL = open(str(work.parent/'poll.js')).read()
def timeline(action, secs=6):
    tl=[]; t0=time.time(); action()
    last=None
    while time.time()-t0 < secs:
        s = page.evaluate(POLL); key=json.dumps(s, sort_keys=True)
        if key!=last: tl.append((round(time.time()-t0,3), s)); last=key
        page.wait_for_timeout(40)
    return tl
globals_store = {'timeline': timeline}
import builtins; builtins._tl = timeline
tl = timeline(lambda: page.get_by_role('button', name='Check Eligibility Now').first.click())
for t,s in tl: out.append(f'{t} {json.dumps(s)[:400]}')
page.screenshot(path=str(work/'04_after_cta.png'))
