#!/usr/bin/env python3
# End-to-end round trip (B2 deliverable): store Feature 1 knowledge -> retrieve it during Feature 2 under a token budget -> prove isolation.
# Uses one persistent demo store. Run: python .github/tools/memory_pipeline/demo_round_trip.py
import os
import re
import sys
from pathlib import Path
os.environ.setdefault('MEMORY_STORE', str(Path(__file__).resolve().parent / 'memory' / 'memory_store.json'))
os.environ['MEMORY_REPO'] = 'serviceforge'
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg
from write_path import ingest
from read_path import retrieve
import extract
import store
from tokens import estimate

MAIN = 'serviceforge:main:dev'
F2 = 'serviceforge:feature/SF-2-parts:dev'
OTHER = 'serviceforge:feature/SF-9-other:dev'
failures = 0


def check(ok, msg):
    global failures
    print(f"  {'PASS' if ok else 'FAIL'}  {msg}")
    if not ok:
        failures += 1


def show(r):
    for idx, i in enumerate(r['items']):
        print(f"     #{idx + 1} [{i['type_tag']}/{i['status']}] {i['title']}  "
              f"(score {i['score']}, rel {i['relevance']}, level {i['level']}, {i['tokens']} tok, ns {i['namespace']})")


print('STEP 1 — WRITE PATH: Feature 1 ("Overlap Booking") knowledge -> namespace', MAIN)
f1 = ingest([c for c in extract.all_repo_candidates() if c.get('source_task') == 'feature-1'], namespace=MAIN)
for r in f1:
    reason = f" — {r['reason']}" if r.get('reason') else ''
    print(f"  {r['outcome']:<9} {r['code']:<3} {r['type_tag']:<10} {r['title']}{reason}")
check(any(r['outcome'] in ('added', 'skipped') and re.search(r'45 minutes', r['title']) for r in f1), 'architectural decision "travel buffer is 45 minutes" stored')
check(any(r['outcome'] in ('added', 'skipped') and re.search(r'TRAVEL_BUFFER_MINUTES', r['title']) for r in f1), 'domain fact TRAVEL_BUFFER_MINUTES = 45 stored')
check(any(r['outcome'] in ('added', 'skipped') and r['type_tag'] == 'bugfix' for r in f1), 'bug-fix lesson (overlap root cause + regression test) stored')
check(any(r['outcome'] == 'discarded' and r['title'] == 'Feature 1 dependencies' for r in f1), 'low-value item ("depends on: None") discarded by the filter')
again = ingest([c for c in extract.all_repo_candidates() if c.get('source_task') == 'feature-1'], namespace=MAIN)
check(all(r['outcome'] != 'added' for r in again), 're-running the write path is idempotent (0 new memories)')

print('\nSTEP 2 — WRITE PATH: Feature 2 starts on its own branch ->', F2)
f2 = ingest([c for c in extract.all_repo_candidates() if c.get('source_task') == 'feature-2'], namespace=F2)
for r in f2:
    print(f"  {r['outcome']:<9} {r['code']:<3} {r['type_tag']:<10} {r['title']}")
check(any(r['outcome'] in ('added', 'skipped') and r['type_tag'] == 'dependency' for r in f2), 'Feature 2 -> Feature 1 dependency stored in the branch namespace')
check(any(r['outcome'] in ('added', 'skipped') and r['type_tag'] == 'decision' for r in f2), 'Feature 2 ADR decision stored in the branch namespace')

other_candidates = [c for c in extract.all_repo_candidates() if c.get('source_task') not in ('feature-1', 'feature-2')]
if other_candidates:
    other_report = ingest(other_candidates, namespace=cfg.namespace())
    print(f"  Other project artifacts: {sum(r['outcome'] == 'added' for r in other_report)} added in {cfg.namespace()}")

print('\nSTEP 3 — READ PATH during Feature 2 execution (ceiling', cfg.TOKEN_CEILING, 'tokens)')
Q1 = 'plan how to reserve parts against a job that is already booked and scheduled for a technician'
r1 = retrieve(prompt=Q1, feature=2, namespace=F2)
print(f'  Planner prompt: "{Q1}"\n  query terms: {", ".join(list(r1["query"]["terms"].keys())[:14])} … (spec: {r1["query"]["spec"]})')
show(r1)
print('\n' + '\n'.join('     | ' + l for l in r1['injection'].split('\n')) + '\n')
check(any(i['namespace'] == MAIN and re.search('API contract', i['title']) for i in r1['items']), 'Feature 1 contract that Feature 2 attaches to (Job / POST /api/jobs) retrieved from main')
check(any(i['namespace'] == MAIN and re.search('time-range conflict', i['title']) for i in r1['items']), 'Feature 1 interval-overlap rule (named in Feature 2 "Depends on") retrieved from main')
check(not any(re.search('45 minutes', i['title']) for i in r1['items']), 'the 45-minute buffer is NOT injected for this prompt (Feature 2 spec says it is not reused directly) — precision, not a miss')
check(r1['tokens'] <= cfg.TOKEN_CEILING, f"injection is {r1['tokens']} tokens <= ceiling {cfg.TOKEN_CEILING}")
raw_files = ['pipeline/decisions/feature-1-decisions.md', 'pipeline/bugs_finding/bug-findings.md', '.github/rules/time-range-conflict-checks.md', 'pipeline/features/feature-1-technician-availability.md']
raw = 0
for f in raw_files:
    with open(os.path.join(cfg.ROOT, f), 'r', encoding='utf8') as fh:
        raw += estimate(fh.read())
print(f"  (loading the 4 Feature 1 source files whole would cost ~{raw} tokens; the injection used {r1['tokens']})")

Q2 = 'implement PartReservationService reserveParts with all-or-nothing stock validation under concurrent requests'
r2 = retrieve(prompt=Q2, feature=2, namespace=F2)
print(f'\n  Developer prompt: "{Q2}"')
show(r2)
check(any(i['namespace'] == F2 and re.search('Feature 2 design', i['title']) for i in r2['items']), 'Feature 2 ADR decision (validate-then-mutate + lock) retrieved from its own branch namespace')

Q3 = 'a reviewer asks whether part reservations must account for the technician travel buffer between jobs'
r3 = retrieve(prompt=Q3, feature=2, namespace=F2)
print(f'\n  Reviewer prompt: "{Q3}"')
show(r3)
rank3 = next((idx + 1 for idx, i in enumerate(r3['items']) if re.search('45 minutes', i['title']) and i['namespace'] == MAIN), 0)
print(f"  -> Feature 1 buffer decision rank: #{rank3 or 'not retrieved'}")
check(1 <= rank3 <= 3, 'Feature 1 ARCHITECTURAL DECISION (45-minute travel buffer) retrieved in the top 3 from main when Feature 2 work asks about it')
check(not any(re.search('Feature 2 dependencies', i['title']) for i in r3['items']), 'memory derived from the active spec is not re-injected (MA-R8)')
check(r3['tokens'] <= cfg.TOKEN_CEILING, f"that injection is {r3['tokens']} tokens <= ceiling {cfg.TOKEN_CEILING}")

print('\nSTEP 4 — TOKEN CEILING under pressure (same query, shrinking budget)')
for c in [500, 300, 150, 80]:
    r = retrieve(prompt=Q1, feature=2, namespace=F2, ceiling=c)
    levels = ','.join(str(i['level']) for i in r['items'])
    print(f"  ceiling {str(c):<3} -> {str(r['tokens']):>3} tokens, {len(r['items'])} items, levels [{levels}]")
    check(r['tokens'] <= c, f'ceiling {c} respected')

print('\nSTEP 5 — NAMESPACE ISOLATION')
as_main = retrieve(prompt=Q2, feature=2, namespace=MAIN)
as_other = retrieve(prompt=Q2, feature=2, namespace=OTHER)
check(not any(i['namespace'] == F2 for i in as_main['items']), 'main cannot see memories written on the Feature 2 branch (until promoted)')
check(not any(i['namespace'] == F2 for i in as_other['items']), 'a different feature branch cannot see Feature 2 memories')
check(any(i['namespace'] == MAIN for i in as_other['items']), 'a different feature branch still sees main (parent) memories')
none_r = retrieve(prompt='how do I configure kubernetes ingress certificates for grafana dashboards', namespace=F2)
check(none_r['injection'] == '', 'an unrelated prompt injects nothing (no memory beats wrong memory)')

db = store.load()
counts = {}
for m in db['memories']:
    counts[m['namespace']] = counts.get(m['namespace'], 0) + 1
print(f"\nSTORE: {cfg.STORE_PATH} — {len(db['memories'])} memories "
      f"({'; '.join(f'{k}: {v}' for k, v in counts.items())})")
print(f'\n{failures} CHECK(S) FAILED' if failures else '\nRound trip complete: all checks passed')
sys.exit(1 if failures else 0)
