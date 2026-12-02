import sys
from playwright.sync_api import sync_playwright
url, out = sys.argv[1], sys.argv[2]
with sync_playwright() as p:
    b = p.chromium.launch()
    for w, h in ((1440, 900), (390, 844)):
        pg = b.new_page(viewport={'width': w, 'height': h}, device_scale_factor=1)
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: m.type == 'error' and errs.append(m.text))
        pg.goto(url, wait_until='networkidle'); pg.wait_for_timeout(600)
        pg.screenshot(path=f'{out}/l_{w}_fold.png'); pg.screenshot(path=f'{out}/l_{w}_full.png', full_page=True)
        print(w, 'scrollW', pg.evaluate('document.documentElement.scrollWidth'), 'H', pg.evaluate('document.documentElement.scrollHeight'), errs)
    b.close()
