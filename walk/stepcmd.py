exec(open(str(work.parent/'helpers.py')).read())
def do_step(label, click, shot):
    before = snap().get('h')
    t0 = time.time(); click()
    tl=[]; last=None
    while time.time()-t0 < 6:
        s = snap(); key=json.dumps(s, sort_keys=True)
        if key!=last: tl.append((round(time.time()-t0,3), s)); last=key
        time.sleep(0.03)
    rec['steps'].append({'label': label, 'from': before, 'timeline': tl})
    page.screenshot(path=str(work/(shot+'.png')))
    for t,s in tl: out.append(f'{t} {json.dumps(s)[:260]}')
    out.append(buttons(1400))
    out.append(page.evaluate("() => { const p=[...document.querySelectorAll('*')].find(e=>/% complete/i.test(e.innerText||'') && e.children.length===0); return p? p.innerText : null }"))
    out.append(json.dumps(guard.summary()))
