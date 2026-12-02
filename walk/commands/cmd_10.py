exec(open(str(work.parent/'stepcmd.py')).read())
page.screenshot(path=str(work/'s2_amount_before.png'))
page.get_by_role('button', name='£50k', exact=True).click()
page.wait_for_timeout(500)
out.append('after preset: ' + json.dumps(snap())[:200])
out.append(page.evaluate("() => { const i=document.querySelector('input[type=text]'); return i? {v:i.value, ph:i.placeholder, im:i.inputMode, ac:i.autocomplete}: null }"))
if 'How much' in (snap().get('h') or ''):
    do_step('amount: £50k preset + Continue', lambda: page.get_by_role('button', name='Continue').click(), 's3')
