// Deterministic functions behind the readout and the calculator. No network, no model.
// Used by the page (ES module) and by tests/readout.test.mjs (node --test).

// FNV-1a 32-bit hash with a murmur3 finaliser (FNV alone splits short sequential ids unevenly),
// mapped to [0, 1).
export function hashUnit(str) {
  let h = 0x811c9dc5;
  for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 0x01000193); }
  h ^= h >>> 16; h = Math.imul(h, 0x85ebca6b); h ^= h >>> 13; h = Math.imul(h, 0xc2b2ae35); h ^= h >>> 16;
  return (h >>> 0) / 4294967296;
}

// Stable assignment: the same visitor always gets the same arm for a given experiment key.
export function assign(visitorId, experimentKey, shareB = 0.5) {
  return hashUnit(`${experimentKey}:${visitorId}`) < shareB ? 'B' : 'A';
}

// Seeded PRNG (mulberry32) so the illustrative dataset is identical on every load.
export function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Inverse standard normal CDF (Acklam), |error| < 1.2e-9.
export function normInv(p) {
  if (!(p > 0 && p < 1)) throw new RangeError('p must be in (0,1)');
  const a = [-39.69683028665376, 220.9460984245205, -275.9285104469687, 138.357751867269, -30.66479806614716, 2.506628277459239];
  const b = [-54.47609879822406, 161.5858368580409, -155.6989798598866, 66.80131188771972, -13.28068155288572];
  const c = [-0.007784894002430293, -0.3223964580411365, -2.400758277161838, -2.549732539343734, 4.374664141464968, 2.938163982698783];
  const d = [0.007784695709041462, 0.3224671290700398, 2.445134137142996, 3.754408661907416];
  const lo = 0.02425, hi = 1 - lo;
  let q, r;
  if (p < lo) { q = Math.sqrt(-2 * Math.log(p)); return (((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1); }
  if (p > hi) { q = Math.sqrt(-2 * Math.log(1 - p)); return -(((((c[0]*q+c[1])*q+c[2])*q+c[3])*q+c[4])*q+c[5]) / ((((d[0]*q+d[1])*q+d[2])*q+d[3])*q+1); }
  q = p - 0.5; r = q * q;
  return (((((a[0]*r+a[1])*r+a[2])*r+a[3])*r+a[4])*r+a[5])*q / (((((b[0]*r+b[1])*r+b[2])*r+b[3])*r+b[4])*r+1);
}

// Chi-square survival for 1 degree of freedom (sample-ratio check).
function erfc(x) {
  const z = Math.abs(x), t = 1 / (1 + 0.5 * z);
  const r = t * Math.exp(-z*z - 1.26551223 + t*(1.00002368 + t*(0.37409196 + t*(0.09678418 + t*(-0.18628806 + t*(0.27886807 + t*(-1.13520398 + t*(1.48851587 + t*(-0.82215223 + t*0.17087277)))))))));
  return x >= 0 ? r : 2 - r;
}
export function chi2p1(x) { return erfc(Math.sqrt(x / 2)); }

// Effect wording: 0.05 -> 0.055 is "+10% relative, +0.5 points". Singular and plural follow the
// number as displayed, so 0.20 -> 0.21 reads "+1 point", never "+1 points".
export function describeEffect(p1, p2) {
  const rel = (p2 - p1) / p1 * 100, pts = (p2 - p1) * 100;
  const f = (v) => v.toFixed(1).replace(/\.0$/, '');
  const sign = (v) => (v >= 0 ? '+' : '−');
  const shownPts = f(Math.abs(pts));
  return `${sign(rel)}${f(Math.abs(rel))}% relative, ${sign(pts)}${shownPts} point${shownPts === '1' ? '' : 's'}`;
}

// Sample size for a two-sided two-proportion z-test (normal approximation), unequal allocation.
// shareB is the share of traffic sent to the proposed arm. Each arm is rounded up on its own and the
// total is their sum, so the three numbers on the page always add up.
export function sampleSize({ p1, p2, alpha = 0.05, power = 0.8, shareB = 0.5 }) {
  if (!(p1 > 0 && p1 < 1 && p2 > 0 && p2 < 1) || p1 === p2) throw new RangeError('rates must differ and lie in (0,1)');
  if (!(shareB > 0 && shareB < 1)) throw new RangeError('allocation must lie in (0,1)');
  const rA = 1 - shareB, rB = shareB;
  const za = normInv(1 - alpha / 2), zb = normInv(power);
  const pbar = rA * p1 + rB * p2;
  const num = za * Math.sqrt(pbar * (1 - pbar) * (1 / rA + 1 / rB)) + zb * Math.sqrt(p1 * (1 - p1) / rA + p2 * (1 - p2) / rB);
  const n = (num * num) / ((p2 - p1) ** 2);
  const perA = Math.ceil(n * rA - 1e-9), perB = Math.ceil(n * rB - 1e-9);
  return { total: perA + perB, perA, perB, method: 'two-sided two-proportion z-test, normal approximation' };
}

export function durationDays(total, dailyEligible) {
  if (!(dailyEligible > 0)) return null;
  return Math.ceil(total / dailyEligible);
}

// Illustrative dataset, made up: phone visitors who refused optional cookies reach the first question
// and are assigned. A = the second cookie question shows (current), B = the refusal is kept (proposed).
// B answers the first question a little more often and completes a few more applications, but a smaller
// share of them qualify. Revenue is per lead sold (each lead to one buyer), less credits and refunds;
// the loan amount requested is recorded and never counted as revenue. Prices are invented.
export function illustrativeEvents({ visitors = 12000, seed = 20261202, key = 'step1-cookie-question' } = {}) {
  const r = rng(seed), ev = [];
  let n = 0;
  const id = () => `e${++n}`;
  for (let i = 0; i < visitors; i++) {
    const v = `v${i}`, arm = assign(v, key);
    ev.push({ id: id(), visitor: v, type: 'exposure', arm });
    if (r() > (arm === 'B' ? 0.72 : 0.70)) continue;
    ev.push({ id: id(), visitor: v, type: 'answered', arm });
    if (r() > 0.46) continue;
    ev.push({ id: id(), visitor: v, type: 'started', arm });
    const requested = 10000 + Math.round(r() * r() * 190) * 5000;
    if (r() > 0.20) continue;
    ev.push({ id: id(), visitor: v, type: 'completed', arm, requested });
    if (r() > (arm === 'B' ? 0.43 : 0.48)) continue;
    ev.push({ id: id(), visitor: v, type: 'qualified', arm });
    if (r() > 0.9) continue;
    const price = 40 + Math.round(r() * 10) * 5;
    ev.push({ id: id(), visitor: v, type: 'sold', arm, revenue: price });
    if (r() < 0.07) ev.push({ id: id(), visitor: v, type: 'credit', arm, revenue: -price });
  }
  // Replays: the same events delivered twice (retries) must not count twice.
  for (let i = 0; i < 40; i++) ev.push({ ...ev[Math.floor(r() * ev.length)] });
  return ev;
}

export function dedupe(events) {
  const seen = new Set(), out = [];
  for (const e of events) { if (!seen.has(e.id)) { seen.add(e.id); out.push(e); } }
  return out;
}

const STEPS = ['answered', 'started', 'completed', 'qualified', 'sold', 'credit'];
const REVENUE = new Set(['sold', 'credit']);

// The readout. Primary metric: net lead revenue per assigned visitor (leads sold minus credits and
// refunds; loan amounts are never revenue). Denominators are every assigned VISITOR, never only those
// who finished, and never raw exposure events: a visitor exposed twice counts once.
export function readout(rawEvents, { shareB = 0.5, key = 'step1-cookie-question', srmAlpha = 0.001, guardrailMaxDropPts = 2 } = {}) {
  const events = dedupe(rawEvents);
  const arms = { A: blank(), B: blank() };
  const assigned = new Map(), perVisitor = new Map(), counted = new Set();
  const reasons = [];
  let unattributed = 0, mismatched = 0, conflicting = 0, repeatExposures = 0, repeatSteps = 0;
  for (const e of events) {
    if (e.type !== 'exposure') continue;
    const prev = assigned.get(e.visitor);
    if (prev === undefined) assigned.set(e.visitor, e.arm);
    else if (prev !== e.arm) conflicting++;
    else repeatExposures++;
  }
  for (const [v, arm] of assigned) {
    arms[arm].assigned++;
    if (assign(v, key, shareB) !== arm) mismatched++;
  }
  for (const e of events) {
    if (e.type === 'exposure') continue;
    const arm = assigned.get(e.visitor);
    if (!arm) { if (REVENUE.has(e.type)) unattributed += e.revenue || 0; continue; }
    if (e.arm !== undefined && e.arm !== arm) mismatched++;
    const a = arms[arm];
    // Once per visitor and type, revenue included: a sale or a credit delivered again under a new id
    // counts once, like any other step.
    const k = `${e.visitor}|${e.type}`;
    if (counted.has(k)) { repeatSteps++; continue; }
    counted.add(k);
    if (REVENUE.has(e.type)) {
      a.revenue += e.revenue || 0;
      perVisitor.set(e.visitor, (perVisitor.get(e.visitor) || 0) + (e.revenue || 0));
      if (e.type === 'credit') a.creditsValue += -(e.revenue || 0);
    }
    if (STEPS.includes(e.type)) a[e.type]++;
    if (e.type === 'completed') a.requested += e.requested || 0;
  }
  for (const k of ['A', 'B']) {
    const a = arms[k];
    let ss = 0;
    for (const [v, c] of perVisitor) if (assigned.get(v) === k) ss += c * c;
    a.rpv = a.assigned ? a.revenue / a.assigned : 0;
    a.rpvVar = a.assigned > 1 ? (ss - a.assigned * a.rpv * a.rpv) / (a.assigned - 1) : 0;
    a.answeredRate = a.assigned ? a.answered / a.assigned : 0;
    a.completedRate = a.assigned ? a.completed / a.assigned : 0;
    a.qualifiedShare = a.completed ? a.qualified / a.completed : 0;
  }
  const A = arms.A, B = arms.B, N = A.assigned + B.assigned;
  const expA = N * (1 - shareB), expB = N * shareB;
  const chi2 = N ? ((A.assigned - expA) ** 2) / expA + ((B.assigned - expB) ** 2) / expB : 0;
  const srmP = chi2p1(chi2);
  const diff = B.rpv - A.rpv;
  const se = Math.sqrt(A.rpvVar / Math.max(A.assigned, 1) + B.rpvVar / Math.max(B.assigned, 1));
  const ci = [diff - 1.96 * se, diff + 1.96 * se];
  const guardDrop = (A.qualifiedShare - B.qualifiedShare) * 100;

  const n = (x) => x.toLocaleString('en-GB');
  let verdict;
  if (srmP < srmAlpha) { verdict = 'blocked'; reasons.push(`Split is off: ${n(A.assigned)} against ${n(B.assigned)} visitors assigned (p = ${srmP.toExponential(1)}). Fix assignment before reading.`); }
  if (unattributed !== 0) { verdict = 'blocked'; reasons.push(`£${n(Math.abs(unattributed))} of lead revenue cannot be tied to an assigned visitor.`); }
  if (conflicting > 0) { verdict = 'blocked'; reasons.push(conflicting === 1 ? '1 exposure puts a visitor already assigned in the other arm.' : `${n(conflicting)} exposures put a visitor already assigned in the other arm.`); }
  if (mismatched > 0) { verdict = 'blocked'; reasons.push(`${mismatched === 1 ? '1 event or assignment carries' : `${n(mismatched)} events or assignments carry`} an arm that differs from the visitor's stable assignment.`); }
  const breached = guardDrop > guardrailMaxDropPts;
  if (!verdict) {
    if (breached) reasons.push(`Guardrail: the share of completed applications that qualify fell ${guardDrop.toFixed(1)} points (illustrative limit: ${guardrailMaxDropPts}).`);
    if (ci[1] < 0) verdict = 'dont_ship';
    else if (breached) verdict = ci[0] > 0 ? 'guardrail_review' : 'guardrail_inconclusive';
    else if (ci[0] > 0) verdict = 'ship';
    else verdict = 'inconclusive';
    if (verdict === 'guardrail_inconclusive' || verdict === 'inconclusive') reasons.push('The 95% interval for net lead revenue per visitor includes zero.');
  }
  return { arms, assignedTotal: N, srm: { chi2, p: srmP }, unattributed, mismatched, conflicting, repeatExposures, repeatSteps,
           primary: { diff, ci }, guardDrop, verdict, reasons, eventsIn: rawEvents.length, eventsCounted: events.length };
}

export const STAMPS = {
  ship: 'Ship',
  dont_ship: "Don't ship",
  inconclusive: 'Inconclusive, keep current',
  guardrail_inconclusive: 'Illustrative guardrail breached; revenue inconclusive.',
  guardrail_review: 'Revenue up, guardrail breached: review before shipping',
  blocked: 'No verdict: data blocked',
};

const money = (x) => `${x < 0 ? '−' : '+'}£${Math.abs(x).toFixed(2)}`;

// The sentence that reads the result. A blocked readout reads nothing: it returns null.
export function mainLine(r) {
  if (r.verdict === 'blocked') return null;
  const { A, B } = r.arms;
  const fmt = (x) => x.toLocaleString('en-GB');
  const revenueClear = r.primary.ci[0] > 0 || r.primary.ci[1] < 0;
  const connector = B.completed > A.completed && !revenueClear ? ', yet' : ';';
  return `Completed applications: ${fmt(B.completed)} proposed against ${fmt(A.completed)} current${connector} net lead revenue per assigned visitor moved ${money(r.primary.diff)} (95% interval ${money(r.primary.ci[0])} to ${money(r.primary.ci[1])}).`;
}

function blank() { return { assigned: 0, answered: 0, started: 0, completed: 0, qualified: 0, sold: 0, credit: 0, revenue: 0, creditsValue: 0, requested: 0 }; }
