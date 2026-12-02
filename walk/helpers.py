POLL = open(str(work.parent/'poll.js')).read()
def snap():
    try: return page.evaluate(POLL)
    except Exception as e: return {'nav': str(e)[:60]}
def timeline(action, secs=6):
    tl=[]; t0=time.time(); action(); last=None
    while time.time()-t0 < secs:
        s = snap(); key=json.dumps(s, sort_keys=True)
        if key!=last: tl.append((round(time.time()-t0,3), s)); last=key
        time.sleep(0.04)
    return tl
def buttons(maxy=2000):
    return page.evaluate("(maxy) => [...document.querySelectorAll('button, a, input, select, textarea, [role=button], [role=radio]')].filter(e=>{const r=e.getBoundingClientRect(); return r.width>0 && r.height>0 && r.top<maxy}).map(e=>e.tagName+(e.type?'['+e.type+']':'')+':'+(e.innerText||e.placeholder||e.getAttribute('aria-label')||'').trim().replace(/\\s+/g,' ').slice(0,60)+' @'+Math.round(e.getBoundingClientRect().top)+'-'+Math.round(e.getBoundingClientRect().bottom))", maxy)
