import { illustrativeEvents, readout, mainLine, STAMPS, sampleSize, durationDays, describeEffect, rng } from './readout.js';

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

// ---------- the prototype ----------
// Current: the second cookie question shows above the first question until it is answered.
// Proposed: the banner refusal stands; no card, a "Cookie settings" link keeps the choice one tap away.
const state = { v: 'current', step: 1, purpose: null, amount: null, card: null, sheet: false, note: null, prefs: { ads: false, stats: false } };
const phone = $('#phone'), slot = $('#cardslot');

const cardVisible = () => !state.card && state.v === 'current' && state.step === 1;
const touched = () => Boolean(state.purpose || state.amount || state.card || state.step > 1 || state.prefs.ads || state.prefs.stats);

function render() {
  phone.dataset.v = state.v; phone.dataset.step = state.step;
  $$('.seg').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.v === state.v)));
  const tag = $('#phone-tag');
  tag.textContent = state.v === 'current' ? 'Reconstruction of the public screen, not their code' : 'Proposed variation, built here';
  tag.classList.toggle('proposed', state.v === 'proposed');
  const show = cardVisible();
  slot.classList.toggle('off', !show);
  slot.setAttribute('aria-hidden', String(!show));
  $$('button', slot).forEach((b) => { b.tabIndex = show ? 0 : -1; });
  $('#cklink').hidden = state.v !== 'proposed';
  $('#cksheet').hidden = !(state.v === 'proposed' && state.sheet);
  $$('.tgl').forEach((t) => { const on = state.prefs[t.dataset.pref]; t.setAttribute('aria-checked', String(on)); t.firstChild.textContent = on ? 'On' : 'Off'; });
  ['step1', 'step2', 'step3'].forEach((id, i) => { $('#' + id).hidden = state.step !== i + 1; });
  $('#back').hidden = state.step === 1;
  $('#reset').hidden = !touched();
  $('#pct').textContent = ['7% complete', '13% complete', '20% complete'][state.step - 1];
  $('#bar1').style.setProperty('--f', ['21%', '39%', '60%'][state.step - 1]);
  $$('.opt').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.p === state.purpose)));
  $$('.pre').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.a === state.amount)));
  const ck = state.card ? `cookie card in Current: ${state.card === 'allow' ? 'Allow' : 'No thanks'}` : null;
  const on = [state.prefs.ads && 'Ads & measurement', state.prefs.stats && 'Site statistics'].filter(Boolean);
  const pr = on.length ? `cookie settings changed in Proposed (${on.join(' and ')} on)` : null;
  const all = [state.purpose, state.amount, ck, pr].filter(Boolean);
  $('#picked').textContent = state.note
    || (all.length ? `So far: ${all.join(', ')}. Kept when you switch versions; Reset clears them.` : 'Tap an answer, then switch versions: your answers stay.');
  count(show);
}

// Counts what sits fully above the fold from the rendered layout of the prototype: offsets are layout
// pixels (unaffected by the phone's scale), the fold is where the fold line is drawn, and the card is
// taken at its full height (a CSS variable) so the number does not depend on the collapse animation.
function count(show) {
  const fold = $('.fold').offsetTop;
  const slotNow = slot.offsetHeight;
  const cardH = show ? parseFloat(getComputedStyle(slot).getPropertyValue('--card-h')) : 0;
  const bottom = (el) => el.offsetTop - slotNow + cardH + el.offsetHeight;
  const seen = $('#seen'), total = $('#total'), label = $('#seen-label');
  if (state.step === 1) {
    const opts = $$('.opt');
    seen.textContent = opts.filter((o) => bottom(o) <= fold).length; total.textContent = opts.length;
    label.textContent = 'answers fully visible without scrolling on this screen';
  } else if (state.step === 2) {
    const pres = $$('.pre');
    seen.textContent = pres.filter((p) => bottom(p) <= fold).length; total.textContent = pres.length;
    label.textContent = `amounts fully visible without scrolling; Continue for a typed amount is ${bottom($('#cont')) <= fold ? 'above' : 'below'} the fold`;
  } else {
    seen.textContent = '3'; total.textContent = '3';
    label.textContent = 'steps of the reconstruction done; the public walk continued to 33%';
  }
}

const go = (fn) => () => { state.note = null; fn(); render(); };
$$('.seg').forEach((b) => b.addEventListener('click', go(() => { state.v = b.dataset.v; state.sheet = false; })));
$$('[data-ck]').forEach((b) => b.addEventListener('click', go(() => { state.card = b.dataset.ck; })));
$$('.opt').forEach((b) => b.addEventListener('click', go(() => { state.purpose = b.dataset.p; state.step = 2; state.sheet = false; })));
$$('.pre').forEach((b) => b.addEventListener('click', go(() => { state.amount = b.dataset.a; state.step = 3; })));
$('#cklink').addEventListener('click', go(() => { state.sheet = !state.sheet; }));
$('#cksheet-close').addEventListener('click', go(() => { state.sheet = false; }));
$$('.tgl').forEach((t) => t.addEventListener('click', go(() => { state.prefs[t.dataset.pref] = !state.prefs[t.dataset.pref]; })));
const amount = $('#amount');
amount.addEventListener('input', () => { amount.value = amount.value.replace(/[^0-9,]/g, '').slice(0, 9); amount.removeAttribute('aria-invalid'); });
$('#cont').addEventListener('click', () => {
  const v = amount.value.replace(/[^0-9]/g, '');
  state.note = null;
  if (!v) { amount.focus(); render(); return; }
  const n = Number(v);
  if (n < 10000 || n > 1000000) {
    amount.setAttribute('aria-invalid', 'true');
    state.note = 'Amounts run from £10,000 to £1,000,000, as their landing page says (“Borrow £10k to £1m”).';
    render(); return;
  }
  state.amount = '£' + n.toLocaleString('en-GB'); state.step = 3; render();
});
$('#back').addEventListener('click', go(() => { state.step = Math.max(1, state.step - 1); }));
const clear = () => { Object.assign(state, { step: 1, purpose: null, amount: null, card: null, sheet: false, note: null, prefs: { ads: false, stats: false } }); amount.value = ''; amount.removeAttribute('aria-invalid'); render(); };
$('#restart').addEventListener('click', clear);
$('#reset').addEventListener('click', clear);
render();

// ---------- the readout (illustrative data) ----------
const gbp = (x, d = 0) => (x < 0 ? '−' : '') + '£' + Math.abs(x).toLocaleString('en-GB', { minimumFractionDigits: d, maximumFractionDigits: d });
const int = (x) => x.toLocaleString('en-GB');
const pct = (x) => (x * 100).toFixed(1) + '%';

function dataset() {
  let ev = illustrativeEvents();
  const br = Object.fromEntries($$('[data-break]').map((c) => [c.dataset.break, c.checked]));
  if (br.replay) { const r = rng(7); ev = ev.concat(Array.from({ length: 200 }, () => ({ ...ev[Math.floor(r() * ev.length)] }))); }
  if (br.reexpose) {
    const exp = ev.filter((e) => e.type === 'exposure');
    const r = rng(11);
    ev = ev.concat(Array.from({ length: 150 }, (_, i) => ({ ...exp[Math.floor(r() * exp.length)], id: `again-${i}` })));
  }
  if (br.split) {
    const drop = new Set(); let k = 0;
    for (const e of ev) if (e.type === 'exposure' && e.arm === 'B' && k++ % 4 === 0) drop.add(e.visitor);
    ev = ev.filter((e) => !drop.has(e.visitor));
  }
  if (br.orphan) ev = ev.concat([{ id: 'orphan-1', visitor: 'unassigned-1', type: 'completed', arm: 'B', requested: 90000 },
    { id: 'orphan-2', visitor: 'unassigned-1', type: 'sold', arm: 'B', revenue: 60 }]);
  if (br.wrongarm) {
    const i = ev.findIndex((e) => e.type === 'sold');
    ev = ev.map((e, j) => (j === i ? { ...e, arm: e.arm === 'A' ? 'B' : 'A' } : e));
  }
  return ev;
}

function renderReadout() {
  const r = readout(dataset());
  const { A, B } = r.arms;
  const blocked = r.verdict === 'blocked';
  const stamp = $('#stamp');
  stamp.textContent = STAMPS[r.verdict];
  stamp.classList.toggle('blocked', blocked);
  stamp.classList.toggle('long', STAMPS[r.verdict].length > 30);
  const line = mainLine(r);
  $('#main').hidden = !line;
  $('#main').textContent = line || '';
  const why = [...r.reasons];
  // Only what the checks found: a zero says nothing and is left out.
  const plural = (n, one, many) => `${int(n)} ${n === 1 ? one : many}`;
  const repeated = r.eventsIn - r.eventsCounted;
  const checks = [`split p = ${r.srm.p < 0.001 ? r.srm.p.toExponential(1) : r.srm.p.toFixed(2)}`];
  if (repeated) checks.push(`${plural(repeated, 'repeated event', 'repeated events')} ignored`);
  const once = [r.repeatExposures && plural(r.repeatExposures, 'repeat exposure', 'repeat exposures'),
    r.repeatSteps && plural(r.repeatSteps, 'repeat step', 'repeat steps')].filter(Boolean);
  if (once.length) checks.push(`${once.join(' and ')} counted once per visitor`);
  if (r.unattributed) checks.push(`untied revenue ${gbp(r.unattributed)}`);
  why.push(`Checks: ${checks.join('; ')}.`);
  $('#why').innerHTML = why.map((w) => `<li>${w}</li>`).join('');
  if (blocked) {
    $('#tab tbody').innerHTML = '<tr class="withheld"><td colspan="3">No figures until the checks pass: a blocked readout is not read.</td></tr>';
    return;
  }
  const rows = [
    ['Assigned visitors', int(A.assigned), int(B.assigned)],
    ['Answered the first question', `${int(A.answered)} <small>${pct(A.answeredRate)}</small>`, `${int(B.answered)} <small>${pct(B.answeredRate)}</small>`],
    ['Started an application', int(A.started), int(B.started)],
    ['Completed an application', `${int(A.completed)} <small>${pct(A.completedRate)}</small>`, `${int(B.completed)} <small>${pct(B.completedRate)}</small>`],
    ['Qualified, share of completed', pct(A.qualifiedShare), pct(B.qualifiedShare)],
    ['Leads sold, one buyer each', int(A.sold), int(B.sold)],
    ['Credits and refunds', `${int(A.credit)} <small>${gbp(-A.creditsValue)}</small>`, `${int(B.credit)} <small>${gbp(-B.creditsValue)}</small>`],
    ['Net lead revenue', gbp(A.revenue), gbp(B.revenue)],
    ['Net lead revenue per assigned visitor', gbp(A.rpv, 2), gbp(B.rpv, 2), 'key'],
    ['<span>Loan amounts requested</span> not revenue, not counted', gbp(A.requested), gbp(B.requested), 'not'],
  ];
  $('#tab tbody').innerHTML = rows.map(([k, a, b, c]) => `<tr${c ? ` class="${c}"` : ''}><td>${k}</td><td>${a}</td><td>${b}</td></tr>`).join('');
}
$$('[data-break]').forEach((c) => c.addEventListener('change', renderReadout));
renderReadout();

// ---------- calculator ----------
function calc() {
  const g = (id) => Number($(id).value);
  const p1 = g('#c-p1') / 100, mde = g('#c-mde') / 100, alpha = g('#c-alpha') / 100, power = g('#c-power') / 100, shareB = g('#c-share') / 100;
  const dailyEl = $('#c-daily');
  const dailyRaw = dailyEl.value.trim(), daily = Number(dailyRaw);
  // An empty field is a choice (no duration yet); a typed value must be a count above 0 and at most
  // DAILY_MAX. A number input whose text is not a number reports an empty value but a bad input.
  const DAILY_MAX = 10000000;
  const dailyBad = dailyEl.validity.badInput || (dailyRaw !== '' && !(daily > 0 && daily <= DAILY_MAX));
  dailyEl.toggleAttribute('aria-invalid', dailyBad);
  const p2 = p1 * (1 + mde);
  const out = $('#c-out');
  if (!($('#c-p1').value !== '' && p1 > 0 && p2 < 1 && mde > 0 && alpha > 0 && alpha < 0.5 && power >= 0.5 && power < 1 && shareB > 0 && shareB < 1)) {
    out.innerHTML = 'Rates must stay between 0 and 100% after the lift, the lift above 0, alpha under 50% and power between 50 and 99%.';
    return;
  }
  const s = sampleSize({ p1, p2, alpha, power, shareB });
  const days = dailyRaw === '' || dailyBad ? null : durationDays(s.total, daily);
  const dayText = dailyBad
    ? (dailyEl.validity.badInput ? 'Enter the daily count in digits.'
      : daily > DAILY_MAX ? `More than ${int(DAILY_MAX)} eligible visitors a day is beyond this calculator; check the count.`
      : 'Eligible visitors a day must be above 0.')
    : days ? `At ${int(daily)} a day: about <strong>${int(days)}</strong> day${days === 1 ? '' : 's'} of assignment, before the wait for leads to sell.`
    : 'Enter your daily count to get a duration.';
  const cap = 56;
  out.innerHTML = `<strong>${int(s.perA)}</strong> current and <strong>${int(s.perB)}</strong> proposed, <strong>${int(s.total)}</strong> in total.<br>
    Detects ${pct(p1)} to ${pct(p2)}: ${describeEffect(p1, p2)}. Method: ${s.method}.<br>
    ${dayText}
    ${days && days > cap ? `<span class="warn">Longer than an 8-week maximum (an assumption): test a bigger change, or size on a step with more traffic.</span>` : ''}`;
}
$$('#calc input').forEach((i) => i.addEventListener('input', calc));
calc();

// ---------- captures ----------
const lb = $('#lightbox');
$$('.shot').forEach((b) => b.addEventListener('click', () => {
  $('#lb-img').src = b.dataset.img; $('#lb-img').alt = b.dataset.cap; $('#lb-cap').textContent = b.dataset.cap + '. Observed on the public site, 2 December 2026.';
  lb.showModal();
}));
$('#lb-close').addEventListener('click', () => lb.close());
lb.addEventListener('click', (e) => { if (e.target === lb) lb.close(); });
