"""Derives the public walk record (evidence/walk_mobile.json) from the raw walk logs, and the
step captures used on the page. Usage: build_evidence.py"""
import json, pathlib, subprocess, statistics, collections
from urllib.parse import urlsplit
root = pathlib.Path(__file__).resolve().parents[1]
raw = root / 'evidence/private/ff_mobile'
if not (raw / 'record.json').exists():
    raise SystemExit(f'raw walk logs not found in {raw}: they are kept out of the public repository; evidence/walk_mobile.json is the published result')
rec = json.loads((raw / 'record.json').read_text())
net = json.loads((raw / 'network.json').read_text())

def usable_at(tl, before):
    """First time the next question is on screen and the point under the options is not the veil."""
    for t, s in tl:
        if s.get('h') and s['h'] != before and 'overlay' not in (s.get('pt') or ''):
            return t
    return None

transitions = []
for st in rec['steps']:
    if isinstance(st.get('timeline'), list):
        t = usable_at(st['timeline'], st['from'])
        veil = any('overlay' in (s.get('pt') or '') for _, s in st['timeline'])
        transitions.append({'answer': st['label'], 'action_to_next_question_s': t, 'veil_seen': veil})
    else:
        transitions.append({'answer': st['label'], 'action_to_next_question_s': None, 'note': st['timeline']})
vals = [x['action_to_next_question_s'] for x in transitions if x['action_to_next_question_s'] is not None]

blocked = collections.Counter()
for a in net['attempts']:
    if not a['allowed']:
        blocked[f"{a['method']} {urlsplit(a['url']).path}"] += 1
finished_hosts = collections.Counter(urlsplit(f['url']).hostname for f in net['finished'])
finished_methods = collections.Counter(f['method'] for f in net['finished'])

# Account for every request the page attempted, not only the stopped and the completed ones.
allowed = [a for a in net['attempts'] if a['allowed']]
key = lambda r: (r['method'], r['url'])
c_allowed = collections.Counter(map(key, allowed))
c_finished = collections.Counter(map(key, net['finished']))
c_failed_allowed = collections.Counter(key(f) for f in net['failed'] if 'BLOCKED_BY_CLIENT' not in (f['error'] or ''))
no_end = c_allowed - c_finished - c_failed_allowed
decided = {a['url'] for a in net['attempts']}
undecided = [r['url'] for r in net['finished'] + net['failed'] if r['url'] not in decided]
accounting = {
  'attempted': len(net['attempts']),
  'stopped_by_guard': len(net['attempts']) - len(allowed),
  'completed': len(net['finished']),
  'cancelled_by_the_page': sum(c_failed_allowed.values()),
  'cancelled_by_the_page_kind': sorted({f['type'] + ' ' + f['method'] + ' ' + f['error'] for f in net['failed'] if 'BLOCKED_BY_CLIENT' not in (f['error'] or '')}),
  'no_recorded_end': sum(no_end.values()),
  'no_recorded_end_kind': sorted({next(a['type'] for a in allowed if key(a) == k) + ' ' + k[0] for k in no_end}),
  'allowed_methods': dict(collections.Counter(a['method'] for a in allowed)),
  'allowed_hosts': dict(collections.Counter(urlsplit(a['url']).hostname for a in allowed)),
  'requests_on_the_wire_the_guard_never_decided_on': len(undecided),
  'note': 'This walk ran with the guard of 2 December 2026, which let allowed requests continue; a redirect '
          'would not have been re-checked. None shows in the log: every completed or failed request is a URL '
          'the guard decided on. The guard now follows and checks each redirect hop itself.',
}
assert accounting['stopped_by_guard'] + accounting['completed'] + accounting['cancelled_by_the_page'] + accounting['no_recorded_end'] == accounting['attempted']

out = {
  'site': 'https://fundingfred.com/business-loans', 'date_utc': rec['started_utc'][:10],
  'started_utc': rec['started_utc'], 'ended_utc': rec['ended_utc'],
  'browser': rec['browser'] + ', iPhone 13 emulation, 390x664 CSS px viewport',
  'cache': 'cold (new browser context)', 'network': 'no throttling, fibre connection in France',
  'trials': 1, 'path': 'CTA "Check Eligibility Now" > Working Capital > £50k > 2 years > Limited Company',
  'cookies': 'Banner: "Let me choose", both optional switches set off (Site statistics was on by default), "Save choices". Step 1 card: "No thanks".',
  'stopped_at': {'progress': '33% COMPLETE', 'question': 'What is your business name?', 'reason': 'first question about identity; nothing typed'},
  'progress_seen': ['7%', '13%', '20%', '27%', '33%'],
  'step1_fold': {'fold_px': 664, 'option_height_px': 66, 'options': 10,
     'with_card': {'first_option_top_px': 526, 'fully_visible': 1, 'partly_visible': 1},
     'without_card': {'first_option_top_px': 308, 'fully_visible': 4, 'partly_visible': 1}},
  'step2_layout': {'presets_bottom_px': 350, 'input_bottom_px': 430, 'presets_auto_advance': True, 'amount_input_inputmode': 'numeric'},
  'transitions': transitions,
  'transition_summary_s': {'n': len(vals), 'median': statistics.median(vals), 'min': min(vals), 'max': max(vals)},
  'guard': {'attempted': len(net['attempts']), 'blocked': sum(blocked.values()), 'blocked_by_endpoint': dict(blocked),
            'completed': len(net['finished']), 'completed_hosts': dict(finished_hosts), 'completed_methods': dict(finished_methods),
            'websockets_opened': len(net['websockets']), 'leaks': rec['guard']['leaks'], 'accounting': accounting},
  'console_errors_other_than_blocked_calls': [c for c in rec['console'] if c['type'] in ('error', 'pageerror') and 'BLOCKED_BY_CLIENT' not in c['text']],
}
(root / 'evidence/walk_mobile.json').write_text(json.dumps(out, indent=1))
img = root / 'site/img'; img.mkdir(parents=True, exist_ok=True)
for src, dst in [('01_landing', 'landing'), ('s1_with_card', 'step1-card'), ('s1_no_card', 'step1-nocard'),
                 ('s2', 'step2'), ('s3', 'step3'), ('s4', 'step4'), ('s5', 'step5')]:
    subprocess.run(['sips', '-Z', '1328', '-s', 'format', 'jpeg', '-s', 'formatOptions', '78',
                    str(raw / f'{src}.png'), '--out', str(img / f'{dst}.jpg')], check=True, capture_output=True)
print(json.dumps(out['transition_summary_s']), json.dumps(out['guard']['blocked_by_endpoint']), out['guard']['leaks'])
