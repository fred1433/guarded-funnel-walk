# guarded-funnel-walk

A way to look at a public lead-generation funnel on a phone while its analytics, conversion and
consent calls are stopped in the browser, and a small, deterministic readout for the A/B test that
comes out of it.

- `walk/guard.py` stops, inside the browser and before any page loads, every non-GET request, every
  request to another host and every first-party `/api/` or collector call. Page loads themselves
  (GET requests to the site) do reach its servers. Redirects are not left to the browser: the guard
  fetches each allowed request without following redirects, checks every hop against the same rules,
  stops the chain at the first forbidden hop, and records any redirect the browser still makes as a
  failure of the walk. Every request is recorded with the decision taken.
- `walk/driver.py` runs one continuous guarded walk, one command file at a time (`walk/commands/`).
  `walk/landing_timing.py` loads the landing page three times, guarded, without clicking.
  Both reach a live third-party site: they are kept for the record, not for routine runs.
- `evidence/walk_mobile.json` and `evidence/landing_timing.json` are the published results
  (conditions, timings, fold geometry, what the guard stopped, and an accounting of every request
  attempted: stopped, completed, cancelled by the page, or with no recorded end). Raw logs and
  captures are not published. The published walk ran before the redirect check was added; its log
  shows no redirect (every completed or failed request is one the guard decided on).
- `site/js/readout.js`: stable assignment by hash, de-duplication by event id and then by visitor,
  split check, arm check on every event including revenue, net lead revenue (sales less credits and
  refunds) tied to an assigned visitor, interval on net lead revenue per assigned visitor, guardrail,
  and a two-proportion sample-size calculator whose arms add up to its total. A blocked readout
  reads no result. No network, no model.

## Tests

```
pip install -r requirements.txt && python -m playwright install chromium
node --test tests/                                 # readout and calculator, 22 tests
python -m pytest tests/test_guard.py -q            # the guard, against a local stand-in server, 3 tests
cd site && python3 -m http.server --bind 127.0.0.1 8835 &
PAGE_URL=http://127.0.0.1:8835/ python -m pytest tests/test_page.py -q   # the page at 1440 and 390, 24 tests
```

`test_guard.py` fires fetch, XHR, sendBeacon, pixels, a tag script, a form post and two redirect
chains that end on collectors at a canary server on 127.0.0.1. With the guard only the page, the
static control files and the allowed first hops arrive; without it (negative control) the calls and
the redirected collectors arrive, which shows the test can fail. The page tests need the captures in
`site/img/`, which are not in this repository; one test (the lightbox) fails without them.
