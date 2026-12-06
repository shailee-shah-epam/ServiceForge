#!/usr/bin/env python3
# Design-vs-build audit: runs the code against the requirement IDs in memory/memory-architecture.md §12 and prints a PASS/FAIL/GAP table.
# Run: python memory/memory_pipeline/validate/audit.py [--json]
import os
import re
import sys
import json
import tempfile
import subprocess

mp = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, mp)
results = []   # {id, level, requirement, status, evidence}


def add(id_, level, requirement, status, evidence):
    results.append({'id': id_, 'level': level, 'requirement': requirement, 'status': status, 'evidence': evidence})


# 1. unit tests carry requirement IDs in their docstrings -> map them
test_file = os.path.join(mp, 'test', 'memory_test.py')
t = subprocess.run([sys.executable, test_file, '-v'], cwd=mp, capture_output=True, text=True)
by_id = {}
for m in re.finditer(r'^(test_\S+) \([^)]*\)\n(.*?)\s+\.\.\. (ok|FAIL|ERROR)$', t.stderr, re.M):
    name, doc, outcome = m.group(1), m.group(2).strip(), m.group(3)
    for id_m in re.finditer(r'\[([^\]]+)\]', doc):
        for req_id in id_m.group(1).split(','):
            by_id.setdefault(req_id.strip(), []).append({'ok': outcome == 'ok', 'name': doc[:90]})


def from_tests(id_, level, req):
    r = by_id.get(id_)
    if not r:
        return add(id_, level, req, 'FAIL', 'no test found')
    add(id_, level, req, 'PASS' if all(x['ok'] for x in r) else 'FAIL', f"{len(r)} test(s): " + ' | '.join(x['name'] for x in r))


import config as cfg
from read_path import build_query
import store
from tokens import estimate
from filter import evaluate

# 2. static / artifact checks
ns = cfg.namespace({'repo': 'ServiceForge', 'branch': 'feature/SF-2-parts', 'env': 'dev'})
add('MA-S1', 'MUST', 'Namespace format repo:branch:env',
    'PASS' if re.match(r'^[a-z0-9._-]+:[^:]+:[a-z0-9-]+$', ns) and len(cfg.read_chain(ns)) == 2 else 'FAIL',
    f"namespace()={ns}; read_chain={' , '.join(cfg.read_chain(ns))}")
os.environ['MEMORY_REPO'] = 'serviceforge'
q = build_query('reserve parts', feature=2)
add('MA-R1', 'MUST', 'Query built from the prompt AND the active feature spec (intent + Depends on)',
    'PASS' if (q['spec'] and 'part' in q['terms'] and 'job' in q['terms'] and q['terms']['part'] == 1 and q['terms']['job'] <= 1) else 'FAIL',
    f"spec={q['spec']}; {len(q['terms'])} weighted terms; prompt terms weight 1.0, spec terms ≤0.6")
from_tests('MA-W1', 'MUST', 'Write hook is non-blocking (always exit 0, returns fast)')
from_tests('MA-W2', 'MUST', 'Retain/Discard filter: discard raw stdout/chatter/secrets/PII, retain only via named rules, with reason codes')
from_tests('MA-W3', 'MUST', 'Every memory has provenance: source_task, timestamp, type_tag, status (+ namespace, hash)')

store_ok = False
store_ev = 'memory_store.json missing'
try:
    with open(os.path.join(cfg.ROOT, 'memory', 'memory_store.json'), 'r', encoding='utf8') as f:
        db = json.load(f)
    need = ['source_task', 'timestamp', 'type_tag', 'status', 'namespace', 'content_hash', 'id']
    missing = [m for m in db['memories'] if any(not m.get(k) for k in need)]
    long = [m for m in db['memories'] if estimate(m['summary']) > cfg.MAX_SUMMARY_TOKENS]
    unsafe = [m for m in db['memories'] if evaluate({'type_tag': m['type_tag'], 'text': m['summary'] + ' ' + m['title']})['code'] == 'D3']
    store_ok = len(db['memories']) > 0 and not missing and not long and not unsafe and db['meta']['embedder'] == cfg.EMBEDDER
    store_ev = (f"{len(db['memories'])} memories; missing provenance: {len(missing)}; over {cfg.MAX_SUMMARY_TOKENS} tokens: {len(long)}; "
                f"secret/PII hits: {len(unsafe)}; embedder recorded: {db['meta']['embedder']}")
except Exception as e:
    store_ev = str(e)
add('MA-W3b', 'MUST', 'The shipped memory_store.json itself satisfies provenance, summary cap, and contains no secrets/PII', 'PASS' if store_ok else 'FAIL', store_ev)
from_tests('MA-W4', 'MUST', 'Write path is idempotent; near-duplicates skipped')
from_tests('MA-W5', 'MUST', 'Concurrent writers cannot corrupt or lose data (lock + atomic rename)')
from_tests('MA-W6', 'MUST', 'Summaries ≤ 110 tokens, identifiers preserved')
from_tests('MA-R2', 'MUST', 'Hybrid ranking: relevance-gated; blends relevance + recency + importance; status-weighted; superseded excluded')
from_tests('MA-R3', 'MUST', 'Injection never exceeds the token ceiling (500 default; tested down to 40)')
from_tests('MA-R4', 'MUST', 'Progressive disclosure: full -> short -> pointer line -> drop')
from_tests('MA-R5', 'MUST', 'No relevant memory => inject nothing')
from_tests('MA-R6', 'MUST', 'Read hook fails open (never blocks a prompt)')
from_tests('MA-R7', 'MUST', 'Session ceiling (2,000) and no re-injection of the same memory')
from_tests('MA-R8', 'MUST', 'Do not inject content already in working context (active spec)')
from_tests('MA-S2', 'MUST', 'Reads: own namespace + main only; no leakage across branches/envs')
from_tests('MA-S3', 'MUST', 'Writes only to the caller namespace (namespace mandatory)')
from_tests('MA-S4', 'MUST', 'Promotion branch -> main on merge, idempotent')

# hook registration
tmp_dir = tempfile.mkdtemp(prefix='sf-set-')
tmp_s = os.path.join(tmp_dir, 'settings.json')
with open(tmp_s, 'w', encoding='utf8') as f:
    json.dump({'hooks': {'Stop': [{'hooks': [{'type': 'command', 'command': 'echo existing'}]}],
                         'UserPromptSubmit': [{'hooks': [{'type': 'command', 'command': 'echo guard'}]}]},
               'permissions': {'deny': ['x']}}, f)
for _ in range(2):
    subprocess.run([sys.executable, os.path.join(mp, 'install_hooks.py'), tmp_s], stdout=subprocess.PIPE, text=True)
with open(tmp_s, 'r', encoding='utf8') as f:
    s = json.load(f)


def cmds(ev):
    return [x['command'] for h in s['hooks'][ev] for x in h['hooks']]


add('MA-H1', 'MUST', 'install_hooks registers Stop + UserPromptSubmit hooks idempotently without removing existing hooks/permissions',
    'PASS' if (len(cmds('Stop')) == 2 and len(cmds('UserPromptSubmit')) == 2 and cmds('Stop')[0] == 'echo existing'
               and cmds('UserPromptSubmit')[0] == 'echo guard' and s['permissions']['deny'][0] == 'x') else 'FAIL',
    f"ran twice; Stop={len(cmds('Stop'))} hooks, UserPromptSubmit={len(cmds('UserPromptSubmit'))} hooks")
demo = subprocess.run([sys.executable, os.path.join(mp, 'demo_round_trip.py')], capture_output=True, text=True, env=dict(os.environ))
add('MA-E1', 'MUST', 'End-to-end round trip: Feature 1 decision stored, retrieved during Feature 2 under ≤500 tokens, isolation proven',
    'PASS' if demo.returncode == 0 else 'FAIL',
    f"demo_round_trip.py exit {demo.returncode}; {demo.stdout.count('PASS')} PASS / {demo.stdout.count('FAIL')} FAIL checks")

# 3. design items that are NOT built -- reported, not hidden
add('MA-C1', 'SHOULD', 'Hierarchical consolidation (episode -> feature summary -> repo lesson) when a namespace grows', 'NOT BUILT', 'designed in §3; the corpus here is 8 memories so it was out of B2 scope')
add('MA-V1', 'SHOULD', 'Real embedding model + vector DB (pgvector)', 'DEVIATION', f'{cfg.EMBEDDER}: signed feature hashing of stems + trigrams; lexical BM25 carries most of the relevance signal; synonyms are not matched')
add('MA-K1', 'SHOULD', 'Model-accurate token counting', 'DEVIATION', f'chars/{cfg.CHARS_PER_TOKEN} estimator (conservative: over-counts typical English ~4 chars/token); not the Claude tokenizer')
add('MA-D1', 'SHOULD', 'Diversity re-ranking (MMR) so near-restatements do not use up the budget', 'NOT BUILT', 'observed: the 45-minute decision and the TRAVEL_BUFFER_MINUTES fact restate each other and can both be injected')
add('MA-G1', 'COULD', 'Graph store for dependency edges', 'NOT BUILT', 'decided against in §4: dependencies are a typed memory + pointer; revisit past ~50 features')
add('MA-O1', 'SHOULD', 'Subagents (design/planner/developer…) receive memory too', 'NOT BUILT', 'the UserPromptSubmit hook sees the human prompt only (not expected to fire for subagent prompts — unverified); the orchestrator should run read_path.py and prepend its output to each subagent prompt')
add('MA-L1', 'SHOULD', 'Both hooks exercised inside a live Claude Code session', 'NOT DONE', 'hooks were run with simulated stdin only (no Claude Code CLI in this environment)')

summary = {}
for r in results:
    summary[r['status']] = summary.get(r['status'], 0) + 1
table = ['| ID | Level | Requirement | Result | Evidence |', '|---|---|---|---|---|']
for r in results:
    table.append(f"| {r['id']} | {r['level']} | {r['requirement']} | **{r['status']}** | {r['evidence'].replace('|', '/')} |")
markdown = '\n'.join(table) + '\n\n' + '   '.join(f'{k}: {v}' for k, v in summary.items()) + '\n'
report_dir = os.path.join(cfg.ROOT, 'memory')
os.makedirs(report_dir, exist_ok=True)
with open(os.path.join(report_dir, 'memory-audit-report.md'), 'w', encoding='utf8') as report:
    report.write('# Memory Audit Report\n\n' + markdown)
if '--json' in sys.argv:
    print(json.dumps({'summary': summary, 'results': results}, indent=2))
else:
    print(markdown, end='')
sys.exit(1 if any(r['level'] == 'MUST' and r['status'] != 'PASS' for r in results) else 0)
