exec(open(str(work.parent/'helpers.py')).read())
out.append(json.dumps(snap()))
out.append(buttons(1400))
page.screenshot(path=str(work/'s2_after_preset.png'))
