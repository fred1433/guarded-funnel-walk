import test from 'node:test';
import assert from 'node:assert/strict';
import { assign, sampleSize, describeEffect, durationDays, illustrativeEvents, readout, dedupe, normInv, mainLine, STAMPS } from '../site/js/readout.js';

const KEY = 'step1-cookie-question';

test('the same visitor always gets the same arm', () => {
  for (let i = 0; i < 500; i++) assert.equal(assign(`v${i}`, 'k'), assign(`v${i}`, 'k'));
  const b = Array.from({ length: 20000 }, (_, i) => assign(`v${i}`, 'k')).filter((x) => x === 'B').length;
  assert.ok(Math.abs(b / 20000 - 0.5) < 0.015, `split ${b}`);
});

test('a replayed event is not counted twice', () => {
  const ev = illustrativeEvents();
  const once = readout(dedupe(ev));
  const twice = readout([...ev, ...ev]);
  assert.deepEqual(twice.arms, once.arms);
  assert.ok(ev.length > dedupe(ev).length, 'the dataset contains replays');
});

test('changing the dataset changes the readout', () => {
  const a = readout(illustrativeEvents({ seed: 1 }));
  const b = readout(illustrativeEvents({ seed: 2 }));
  assert.notEqual(a.arms.A.revenue, b.arms.A.revenue);
});

test('a broken split blocks the verdict', () => {
  const ev = illustrativeEvents();
  const drop = new Set();
  let k = 0;
  for (const e of ev) if (e.type === 'exposure' && e.arm === 'B' && k++ % 4 === 0) drop.add(e.visitor);
  const r = readout(ev.filter((e) => !drop.has(e.visitor)));
  assert.equal(r.verdict, 'blocked');
  assert.match(r.reasons.join(' '), /Split is off/);
});

test('revenue that cannot be tied to an assigned visitor blocks the verdict', () => {
  const ev = illustrativeEvents();
  ev.push({ id: 'orphan', visitor: 'nobody', type: 'sold', arm: 'B', revenue: 60 });
  const r = readout(ev);
  assert.equal(r.verdict, 'blocked');
  assert.match(r.reasons.join(' '), /cannot be tied/);
});

test('loan amounts requested are never counted as revenue', () => {
  const r = readout(illustrativeEvents());
  const ev = dedupe(illustrativeEvents());
  const rev = ev.filter((e) => e.type === 'sold' || e.type === 'credit').reduce((s, e) => s + e.revenue, 0);
  assert.equal(r.arms.A.revenue + r.arms.B.revenue, rev);
  assert.ok(r.arms.A.requested + r.arms.B.requested > 1000 * rev);
});

test('net revenue deducts credits and refunds', () => {
  const r = readout(illustrativeEvents());
  for (const k of ['A', 'B']) {
    const a = r.arms[k];
    assert.ok(a.credit > 0 && a.creditsValue > 0);
    const ev = dedupe(illustrativeEvents()).filter((e) => e.type === 'sold' && assign(e.visitor, KEY) === k);
    assert.equal(a.revenue, ev.reduce((s, e) => s + e.revenue, 0) - a.creditsValue);
  }
});

test('denominators are everyone assigned, not only finishers', () => {
  const r = readout(illustrativeEvents());
  assert.equal(r.arms.A.assigned + r.arms.B.assigned, 12000);
  assert.ok(Math.abs(r.arms.B.rpv - r.arms.B.revenue / r.arms.B.assigned) < 1e-9);
});

// --- cases added on 2 December 2026, each fails on the previous code ---

test('a visitor exposed twice, with two event ids, is assigned once', () => {
  const ev = illustrativeEvents();
  const first = ev.find((e) => e.type === 'exposure');
  const r0 = readout(ev);
  const r1 = readout([...ev, { ...first, id: 'again-1' }, { ...first, id: 'again-2' }]);
  assert.equal(r1.assignedTotal, r0.assignedTotal);
  assert.equal(r1.repeatExposures, 2);
  assert.equal(r1.arms[first.arm].rpv, r0.arms[first.arm].rpv);
});

test('a funnel step sent twice with new ids counts once per visitor', () => {
  const ev = illustrativeEvents();
  const done = ev.filter((e) => e.type === 'completed').slice(0, 30);
  const r0 = readout(ev);
  const r1 = readout([...ev, ...done.map((e, i) => ({ ...e, id: `dup-${i}` }))]);
  assert.deepEqual([r1.arms.A.completed, r1.arms.B.completed], [r0.arms.A.completed, r0.arms.B.completed]);
  assert.deepEqual([r1.arms.A.requested, r1.arms.B.requested], [r0.arms.A.requested, r0.arms.B.requested]);
});

test('a sale tagged with the other arm blocks the verdict', () => {
  const ev = illustrativeEvents();
  const i = ev.findIndex((e) => e.type === 'sold');
  ev[i] = { ...ev[i], arm: ev[i].arm === 'A' ? 'B' : 'A' };
  const r = readout(ev);
  assert.equal(r.verdict, 'blocked');
  assert.ok(r.mismatched >= 1);
});

test('a visitor exposed in both arms blocks the verdict', () => {
  const ev = illustrativeEvents();
  const first = ev.find((e) => e.type === 'exposure');
  const r = readout([...ev, { ...first, id: 'flip', arm: first.arm === 'A' ? 'B' : 'A' }]);
  assert.equal(r.verdict, 'blocked');
  assert.equal(r.conflicting, 1);
});

test('revenue with no assignment does not move the loan amounts of an arm', () => {
  const ev = illustrativeEvents();
  const r0 = readout(ev);
  const r1 = readout([...ev, { id: 'o1', visitor: 'unassigned-1', type: 'completed', arm: 'B', requested: 90000 },
    { id: 'o2', visitor: 'unassigned-1', type: 'sold', arm: 'B', revenue: 60 }]);
  assert.equal(r1.arms.B.requested, r0.arms.B.requested);
  assert.equal(r1.verdict, 'blocked');
});

test('a blocked readout reads no result', () => {
  const ev = illustrativeEvents();
  ev.push({ id: 'orphan', visitor: 'nobody', type: 'sold', arm: 'B', revenue: 60 });
  assert.equal(mainLine(readout(ev)), null);
});

test('the illustrative scenario: more completed applications, guardrail breached, revenue inconclusive', () => {
  const r = readout(illustrativeEvents());
  assert.ok(r.arms.B.completed > r.arms.A.completed);
  assert.ok(r.arms.B.answeredRate > r.arms.A.answeredRate);
  assert.equal(r.verdict, 'guardrail_inconclusive');
  assert.equal(STAMPS[r.verdict], 'Illustrative guardrail breached; revenue inconclusive.');
  assert.ok(r.primary.ci[0] < 0 && r.primary.ci[1] > 0);
  assert.match(mainLine(r), /, yet net lead revenue/);
});

test('the connector is not "yet" when completed applications did not rise', () => {
  const r = readout(illustrativeEvents());
  const swapped = { ...r, arms: { A: r.arms.B, B: r.arms.A } };
  assert.doesNotMatch(mainLine(swapped), /yet/);
});

test('illustrative orders of magnitude match the calculator default', () => {
  const r = readout(illustrativeEvents());
  for (const k of ['A', 'B']) {
    assert.ok(r.arms[k].answeredRate > 0.65 && r.arms[k].answeredRate < 0.76);
    assert.ok(r.arms[k].completedRate > 0.04 && r.arms[k].completedRate < 0.09);
    assert.ok(r.arms[k].rpv > 0.5 && r.arms[k].rpv < 5);
  }
});

test('effect wording: 5% to 5.5% reads +10% relative, +0.5 points; one point is singular', () => {
  assert.equal(describeEffect(0.05, 0.055), '+10% relative, +0.5 points');
  assert.equal(describeEffect(0.2, 0.21), '+5% relative, +1 point');
  assert.equal(describeEffect(0.7, 0.721), '+3% relative, +2.1 points');
});

test('sample size: the arms add up to the total', () => {
  for (const [p1, p2, shareB] of [[0.05, 0.055, 0.5], [0.7, 0.721, 0.5], [0.05, 0.055, 0.2], [0.3, 0.33, 0.35]]) {
    const s = sampleSize({ p1, p2, shareB });
    assert.equal(s.perA + s.perB, s.total, `${p1} ${p2} ${shareB}`);
  }
  assert.equal(sampleSize({ p1: 0.05, p2: 0.055 }).total, 62468);
  assert.equal(sampleSize({ p1: 0.7, p2: 0.721 }).total, 14642);
});

test('sample size matches the textbook value and reacts to allocation', () => {
  const s = sampleSize({ p1: 0.05, p2: 0.055 });
  assert.ok(Math.abs(s.perA - 31234) < 60, `perA ${s.perA}`);
  assert.equal(s.method, 'two-sided two-proportion z-test, normal approximation');
  const u = sampleSize({ p1: 0.05, p2: 0.055, shareB: 0.2 });
  assert.ok(u.total > s.total);
  assert.equal(durationDays(1000, 300), 4);
  assert.equal(durationDays(1000, 0), null);
  assert.equal(durationDays(1000, NaN), null);
  assert.throws(() => sampleSize({ p1: 0.05, p2: 0.05 }));
  assert.ok(Math.abs(normInv(0.975) - 1.959964) < 1e-5);
});

// --- cases added after the second review, each fails on the previous code ---

test('a sale or a credit delivered again under a new id counts once in revenue', () => {
  const ev = illustrativeEvents();
  const sale = ev.find((e) => e.type === 'sold');
  const credit = ev.find((e) => e.type === 'credit');
  const r0 = readout(ev);
  const r1 = readout([...ev, { ...sale, id: 'resent-sale' }, { ...credit, id: 'resent-credit' }]);
  for (const k of ['A', 'B']) {
    assert.equal(r1.arms[k].revenue, r0.arms[k].revenue, k);
    assert.equal(r1.arms[k].creditsValue, r0.arms[k].creditsValue, k);
    assert.equal(r1.arms[k].rpv, r0.arms[k].rpv, k);
    assert.equal(r1.arms[k].sold, r0.arms[k].sold, k);
  }
  assert.equal(r1.repeatSteps, r0.repeatSteps + 2);
});

test('reasons agree with their number and format thousands', () => {
  const ev = illustrativeEvents();
  const i = ev.findIndex((e) => e.type === 'sold');
  ev[i] = { ...ev[i], arm: ev[i].arm === 'A' ? 'B' : 'A' };
  const one = readout(ev).reasons.join(' ');
  assert.match(one, /1 event or assignment carries an arm/);
  const drop = new Set();
  let k = 0;
  const base = illustrativeEvents();
  for (const e of base) if (e.type === 'exposure' && e.arm === 'B' && k++ % 4 === 0) drop.add(e.visitor);
  const split = readout(base.filter((e) => !drop.has(e.visitor))).reasons.join(' ');
  assert.match(split, /Split is off: \d{1,3},\d{3} against \d{1,3},\d{3} visitors/);
});
