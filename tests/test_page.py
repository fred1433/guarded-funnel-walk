"""Interaction tests of the page, at 1440 and 390. Run against a local preview or the live URL:
PAGE_URL=http://127.0.0.1:8835/ venv python -m pytest tests/test_page.py -q"""
import os, pytest
from playwright.sync_api import sync_playwright

URL = os.environ.get('PAGE_URL', 'http://127.0.0.1:8835/')
OLD_WORDING = ['\u2014', '+1 points', 'third-party calls blocked', 'first-party only']
_LOCAL = os.path.join(os.path.dirname(__file__), '.banned_local')  # wording of earlier drafts, kept out of the repo
if os.path.exists(_LOCAL):
    OLD_WORDING += [w.strip() for w in open(_LOCAL) if w.strip()]


@pytest.fixture(scope='module', params=[(1440, 900), (390, 844)], ids=['1440', '390'])
def page(request):
    w, h = request.param
    with sync_playwright() as p:
        b = p.chromium.launch()
        pg = b.new_page(viewport={'width': w, 'height': h})
        pg.errors = []
        pg.on('pageerror', lambda e: pg.errors.append(str(e)))
        pg.goto(URL, wait_until='networkidle')
        yield pg
        b.close()


def seen(pg):
    return int(pg.text_content('#seen'))


def settle(pg):
    pg.wait_for_timeout(400)


def tops(pg):
    scale = pg.evaluate('parseFloat(getComputedStyle(document.querySelector("#phone")).transform.split("(")[1])')
    t = pg.eval_on_selector_all('.opt', 'els => els.map(e => e.getBoundingClientRect().top - document.querySelector("#screen").getBoundingClientRect().top)')
    return [x / scale for x in t]


def test_no_js_errors_no_overflow(page):
    assert page.errors == []
    assert page.evaluate('document.documentElement.scrollWidth') <= page.viewport_size['width']


def test_old_wording_absent(page):
    text = page.text_content('body')  # includes closed details
    for w in OLD_WORDING:
        assert w.lower() not in text.lower(), w


def test_claim_on_first_screen_and_bounded_wording(page):
    page.reload(wait_until='networkidle')
    box = page.locator('#claim').bounding_box()
    assert box['y'] + box['height'] <= page.viewport_size['height'], 'the 1 to 4 finding is on the first screen'
    claim = page.text_content('#claim')
    assert '1 → 4' in claim and 'guarded 390 × 664 walkthrough' in claim
    assert 'In this guarded mobile walkthrough' in page.text_content('.lede')
    assert page.text_content('.fold span') == 'Fold in this 390 × 664 emulation'
    limits = page.text_content('.facts')
    assert '/api/consent' in limits and '/api/experiments/assign' in limits and 'keyboard was not observed' in limits


def test_identity_in_footer_only(page):
    assert page.locator('.mast .brand').count() == 0 and page.locator('.foot .brand').count() == 1
    assert 'Frederic de Lavenne de Choulot' in page.text_content('.foot')
    assert page.get_attribute('.foot .cal', 'href') == 'https://cal.theaipipe.com'


def test_current_has_card_proposed_keeps_refusal(page):
    page.reload(wait_until='networkidle')
    assert seen(page) == 1 and page.is_visible('.ckcard')
    t = tops(page)
    assert abs(t[0] - 526) < 2 and abs(t[1] - t[0] - 78) < 2
    page.click('.seg[data-v="proposed"]'); settle(page)
    assert seen(page) == 4 and page.get_attribute('#cardslot', 'aria-hidden') == 'true'
    assert abs(tops(page)[0] - 308) < 2
    assert page.is_visible('#cklink')
    page.click('#cklink'); assert page.is_visible('#cksheet') and 'Off' in page.text_content('#cksheet')
    assert seen(page) == 4, 'opening the settings changes nothing on the count'
    ads = '.tgl[data-pref="ads"]'
    assert page.get_attribute(ads, 'aria-checked') == 'false'
    page.click(ads)
    assert page.get_attribute(ads, 'aria-checked') == 'true' and page.text_content(ads) == 'On'
    assert page.get_attribute('.tgl[data-pref="stats"]', 'aria-checked') == 'false'
    assert 'Ads & measurement on' in page.text_content('#picked') and page.is_visible('#reset')
    page.click(ads); assert page.text_content(ads) == 'Off' and 'cookie settings' not in page.text_content('#picked')
    page.click('#cksheet-close'); assert not page.is_visible('#cksheet')
    # Proposed never asks again, on any screen.
    page.click('.opt[data-p="Expansion"]'); settle(page)
    assert page.is_visible('#step2') and page.get_attribute('#cardslot', 'aria-hidden') == 'true'
    assert seen(page) == 6 and 'above' in page.text_content('#seen-label')
    page.click('.seg[data-v="current"]'); settle(page)
    assert page.is_visible('#step2'), 'switching keeps the screen'
    assert 'Expansion' in page.text_content('#picked') and not page.is_visible('#cklink')
    page.click('#back'); settle(page)
    assert page.get_attribute('.opt[data-p="Expansion"]', 'aria-pressed') == 'true'
    assert seen(page) == 1, 'back on the first question in Current, the unanswered card is there again'


def test_no_thanks_then_proposed_then_reset(page):
    page.reload(wait_until='networkidle')
    assert not page.is_visible('#reset')
    page.click('[data-ck="no"]'); settle(page)
    assert seen(page) == 4 and 'No thanks' in page.text_content('#picked')
    page.click('.seg[data-v="proposed"]'); settle(page)
    assert seen(page) == 4
    page.click('.seg[data-v="current"]'); settle(page)
    assert page.is_visible('#reset')
    page.click('#reset'); settle(page)
    assert page.is_visible('.ckcard') and seen(page) == 1, 'Reset brings the comparison back'
    assert not page.is_visible('#reset')


def test_amount_is_bounded(page):
    page.reload(wait_until='networkidle')
    page.click('.seg[data-v="proposed"]'); page.click('.opt[data-p="Marketing"]'); settle(page)
    page.click('#cont'); assert page.is_visible('#step2')
    page.fill('#amount', '0'); page.click('#cont')
    assert page.is_visible('#step2') and '£10,000 to £1,000,000' in page.text_content('#picked')
    assert page.get_attribute('#amount', 'aria-invalid') == 'true'
    page.fill('#amount', '100000000000000000000000'); page.click('#cont')
    assert page.is_visible('#step2') and len(page.input_value('#amount')) <= 9
    page.fill('#amount', '75000'); page.click('#cont')
    assert page.is_visible('#step3') and '£75,000' in page.text_content('#picked')
    page.click('#restart'); settle(page)
    assert page.is_visible('#step1') and seen(page) == 4


def test_readout_and_breakers(page):
    page.reload(wait_until='networkidle')
    assert page.text_content('#stamp') == 'Illustrative guardrail breached; revenue inconclusive.'
    assert ', yet net lead revenue' in page.text_content('#main')
    assert 'Net lead revenue per assigned visitor' in page.text_content('#tab')
    checks = page.text_content('#why')
    assert 'Checks:' in checks and ' 0 ' not in checks and '£0' not in checks and 'untied' not in checks
    page.check('[data-break="replay"]')
    assert page.text_content('#stamp').startswith('Illustrative') and '240 repeated' in page.text_content('#why')
    page.uncheck('[data-break="replay"]')
    page.check('[data-break="reexpose"]')
    assert page.text_content('#stamp').startswith('Illustrative') and '150 repeat exposures' in page.text_content('#why')
    assert '12,000' in page.text_content('#tab') or '5,988' in page.text_content('#tab')
    page.uncheck('[data-break="reexpose"]')
    for b, why in (('split', 'Split is off: 5,988 against 4,507'), ('orphan', 'cannot be tied'),
                   ('wrongarm', '1 event or assignment carries an arm')):
        page.check(f'[data-break="{b}"]')
        assert page.text_content('#stamp').startswith('No verdict') and why in page.text_content('#why'), b
        assert not page.is_visible('#main'), 'a blocked readout reads no result'
        assert 'No figures' in page.text_content('#tab') and '£' not in page.text_content('#tab')
        page.uncheck(f'[data-break="{b}"]')
    assert page.text_content('#stamp').startswith('Illustrative')


def test_loan_amounts_do_not_stick_at_390(page):
    page.reload(wait_until='networkidle')
    gap = page.evaluate("""() => { const c = document.querySelectorAll('#tab tr.not td');
      return c[2].getBoundingClientRect().left - c[1].getBoundingClientRect().right; }""")
    assert gap >= 0
    pad = page.evaluate("parseFloat(getComputedStyle(document.querySelectorAll('#tab tr.not td')[2]).paddingLeft)")
    assert pad >= 10


def test_calculator(page):
    page.reload(wait_until='networkidle')
    out = page.text_content('#c-out')
    assert page.input_value('#c-daily') == ''
    assert '+3% relative, +2.1 points' in out and '7,321' in out and '14,642' in out
    assert 'days' not in out and 'Enter your daily count' in out
    page.fill('#c-daily', '400')
    assert 'about 37 days' in page.text_content('#c-out') and 'maximum' not in page.text_content('#c-out')
    page.fill('#c-daily', '100')
    assert 'maximum' in page.text_content('#c-out')
    page.fill('#c-daily', '')
    assert 'Enter your daily count' in page.text_content('#c-out')
    for bad in ('0', '-20'):
        page.fill('#c-daily', bad)
        assert 'must be above 0' in page.text_content('#c-out') and 'days' not in page.text_content('#c-out'), bad
        assert page.get_attribute('#c-daily', 'aria-invalid') is not None
    page.fill('#c-daily', '1e400'); assert 'in digits' in page.text_content('#c-out')
    page.fill('#c-daily', '12000000'); assert 'More than 10,000,000' in page.text_content('#c-out')
    page.fill('#c-daily', '20000')
    out = page.text_content('#c-out')
    assert 'At 20,000 a day: about 1 day of assignment' in out and '1 days' not in out
    assert page.get_attribute('#c-daily', 'aria-invalid') is None
    page.fill('#c-daily', '')
    page.fill('#c-p1', '20'); page.fill('#c-mde', '5')
    assert '+1 point.' in page.text_content('#c-out') or '+1 point' in page.text_content('#c-out')
    assert '+1 points' not in page.text_content('#c-out')
    page.fill('#c-p1', '5'); page.fill('#c-mde', '10')
    assert '31,234' in page.text_content('#c-out') and '62,468' in page.text_content('#c-out')
    page.fill('#c-p1', '95')
    assert 'Rates must stay' in page.text_content('#c-out')
    page.fill('#c-p1', ''); assert 'Rates must stay' in page.text_content('#c-out')


def test_measurement_wording(page):
    how = page.text_content('.more')
    for s in ('143 requests', '95 GET', '4 page-data GETs', '16 GETs', 'nothing was submitted', 'two of the three timed steps',
              '8 funnel events (all on the landing page)', 'six settings reads (two endpoints, three each)',
              '125 GETs completed, 14 event calls stopped', 'Not legal advice'):
        assert s.lower() in how.lower(), s
    rail = page.text_content('.rail')
    assert 'Reached 1.10 s after choosing a purpose' in rail and 'Reached 0.85 s after choosing a term' in rail


def test_lightbox(page):
    page.reload(wait_until='networkidle')
    page.click('.ticks li.stop .shot')
    assert page.is_visible('#lightbox') and 'business name' in page.text_content('#lb-cap')
    page.click('#lb-close')
    assert not page.is_visible('#lightbox')
