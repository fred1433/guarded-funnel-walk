FOLD = page.viewport_size['height']
def above_fold():
    return page.evaluate("(f) => [...document.querySelectorAll('button')].filter(e=>e.type==='submit' && e.getBoundingClientRect().height>0).map(e=>{const r=e.getBoundingClientRect(); return {t:e.innerText.trim().replace(/\\s+/g,' ').slice(0,30), top:Math.round(r.top), bottom:Math.round(r.bottom), full: r.bottom<=f, part: r.top<f}})", FOLD)
rec['step1_with_card'] = 'from res_6: options start 526-592 (Working Capital), 604-670 (Expansion); fold %d' % FOLD
rec['step1_after_card'] = above_fold()
out.append(json.dumps(rec['step1_after_card']))
out.append(page.evaluate("() => { const p=[...document.querySelectorAll('*')].find(e=>/% complete/i.test(e.innerText||'') && e.children.length===0); return p? p.innerText : null }"))
