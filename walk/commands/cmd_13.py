exec(open(str(work.parent/'stepcmd.py')).read())
rec['steps'].append({'label': 'amount: £50k preset (auto-advances)', 'timeline': 'not captured: preset click advanced on its own, still on amount screen with overlay at +0.5 s'})
do_step('term: 2 years', lambda: page.locator('button').filter(has_text='2 years').first.click(), 's4')
