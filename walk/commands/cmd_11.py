exec(open(str(work.parent/'stepcmd.py')).read())
out.append(page.evaluate("() => [...document.querySelectorAll('button')].map(b=>JSON.stringify([b.innerText, b.getAttribute('aria-label'), b.getAttribute('aria-pressed')]))"))
page.locator('button').filter(has_text='£50k').first.click()
page.wait_for_timeout(500)
out.append('after preset: ' + json.dumps(snap())[:200])
out.append(page.evaluate("() => { const i=document.querySelector('input[type=text]'); return i? {v:i.value, ph:i.placeholder, im:i.inputMode, ac:i.autocomplete}: null }"))
if 'How much' in (snap().get('h') or ''):
    do_step('amount: £50k preset + Continue', lambda: page.get_by_role('button', name='Continue').click(), 's3')
