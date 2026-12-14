#!/usr/bin/env python3
# Per-feature token report. READ-ONLY on the ledger; writes <store dir>/feature-<N>-token-report.md atomically.
# CLI: python token_report.py FEATURE   (always "in progress"; only lifecycle `complete` may write "final")
import os, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg, ledger

FULL = 'full rendered readable store'
BUCKETS = (('duplicate of', 'cross-namespace duplicate'), ('relevance', 'below relevance gate'), ('token budget', 'token budget'),
           ('max items', 'max items'), ('already in working context', 'active spec already loaded'),
           ('already injected', 'already injected this session'))


def bucket(reason):
    return next((name for prefix, name in BUCKETS if (reason or '').startswith(prefix)), 'other')


def pct(part, whole):
    return f'{100 * part / whole:.0f}%' if whole else 'n/a'


def aggregate(feature, store_file=None):
    rows, usage = {}, {}
    for e in ledger.read(store_file):
        if e.get('source', 'live') != 'live' or e.get('feature') != feature:
            continue
        agent = e.get('agent') or 'hook'
        if e.get('kind') == 'read':
            r = rows.setdefault(agent, dict(reads=0, tokens=0, items=0, ceiling=0, cmp=0, sel=0, base=0,
                                            src=0, src_sel=0, src_base=0, avoided=0, skips={}))
            t = e.get('tokens', 0)
            r['reads'] += 1
            r['tokens'] += t
            r['items'] += len(e.get('retrieved', []))
            r['ceiling'] = e.get('ceiling', r['ceiling'])
            r['avoided'] += e.get('dedupe_tokens_avoided', 0)
            if e.get('baseline_method') == FULL:
                r['cmp'] += 1
                r['sel'] += t
                r['base'] += e.get('baseline_tokens', 0)
            if 'source_baseline_tokens' in e:
                r['src'] += 1
                r['src_sel'] += t
                r['src_base'] += e['source_baseline_tokens']
            for s in e.get('skipped', []):
                b = bucket(s.get('reason'))
                r['skips'][b] = r['skips'].get(b, 0) + 1
        elif e.get('kind') == 'agent_usage':
            u = usage.setdefault(agent, dict(n=0, inp=0, out=0, src=set()))
            u['n'] += 1
            u['inp'] += e.get('input_tokens') or 0
            u['out'] += e.get('output_tokens') or 0
            u['src'].add(e.get('usage_source', 'manual'))
    return rows, usage


def reduction(rows, order, n, sel, base):
    L = ['| Agent | Comparable reads | With memory | Baseline | Est. reduction | % |', '|---|---:|---:|---:|---:|---:|']
    tn = ts = tb = 0
    for a in order:
        r = rows[a]
        L.append(f"| {a} | {r[n]} | {r[sel]} | {r[base]} | {r[base] - r[sel]} | {pct(r[base] - r[sel], r[base])} |")
        tn, ts, tb = tn + r[n], ts + r[sel], tb + r[base]
    L.append(f"| **Total** | {tn} | {ts} | {tb} | {tb - ts} | {pct(tb - ts, tb)} |")
    return L


def render(feature, status, store_file=None):
    rows, usage = aggregate(feature, store_file)
    order = [a for a in cfg.AGENT_BUDGETS if a in rows] + sorted(a for a in rows if a not in cfg.AGENT_BUDGETS)
    L = [f'# Feature {feature} token report: {status.upper()}', '', f'Generated: {datetime.now(timezone.utc).isoformat()}', '',
         'All counts are character-based estimates, ceil(characters/3.5), of memory context the pipeline generated: not provider usage, '
         'not confirmed agent consumption, not billed tokens. Baselines are hypothetical loads, not measured runs without memory. '
         'The two baseline methods below are never added together. An IN PROGRESS report covers only the phases run so far.', '',
         '## 1. Memory context injected per agent (estimated)', '',
         '| Phase | Agent | Reads | Injected | Avg/read | Ceiling | Advisory context | Avg share |', '|---|---|---:|---:|---:|---:|---:|---:|']
    for a in order:
        r, b = rows[a], cfg.AGENT_BUDGETS.get(a, {})
        avg, ctx = r['tokens'] / r['reads'], b.get('total_context')
        L.append(f"| {b.get('phase', '-')} | {a} | {r['reads']} | {r['tokens']} | {avg:.0f} | {r['ceiling']} | "
                 f"{ctx or 'n/a'} | {pct(avg, ctx) if ctx else 'n/a'} |")
    L.append(f"| | **Total** | {sum(r['reads'] for r in rows.values())} | {sum(r['tokens'] for r in rows.values())} | | | | |")
    L += ['', '## 2. Estimated reduction vs full rendered readable store (hypothetical)', ''] + reduction(rows, order, 'cmp', 'sel', 'base')
    L += ['', '## 3. Estimated reduction vs loading whole source files of the retrieved memories (different method)', '',
          'Agents must still read mandatory artifacts; this is the cost of using whole files instead of the memory excerpt. '
          'Negative values mean the excerpt cost more than the file (tiny file or unresolved pointer).', ''] \
        + reduction(rows, order, 'src', 'src_sel', 'src_base')
    L += ['', '## 4. Items not injected, by reason', '', '| Agent | Reason | Count |', '|---|---|---:|']
    for a in order:
        for reason, count in sorted(rows[a]['skips'].items()):
            L.append(f'| {a} | {reason} | {count} |')
    L += ['', f"Cross-namespace duplicates avoided: up to {sum(r['avoided'] for r in rows.values())} tokens (upper bound: level-2 size). "
          'With a fixed ceiling, the freed budget is normally refilled by other relevant memories rather than saved.', '',
          '## 5. Agent-reported token usage', '']
    if usage:
        L += ['| Agent | Reports | Input | Output | Source |', '|---|---:|---:|---:|---|']
        L += [f"| {a} | {u['n']} | {u['inp']} | {u['out']} | {', '.join(sorted(u['src']))} |" for a, u in sorted(usage.items())]
        L.append('\nValues are as supplied by the caller; the pipeline does not verify them.')
    else:
        L.append('Unavailable. The pipeline cannot see model usage. If the host exposes it, record it with '
                 '`lifecycle.py usage FEATURE PHASE --input-tokens N --output-tokens M --source provider`.')
    L += mode_section(feature, store_file)
    return '\n'.join(L).rstrip() + '\n'             


def write(feature, status='in progress', store_file=None):
    path = Path(store_file or cfg.STORE_PATH).parent / f'feature-{feature}-token-report.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    try:
        tmp.write_text(render(feature, status, store_file), encoding='utf-8')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return path

def run_modes(feature, store_file=None):
    modes = {}
    for e in ledger.read(store_file):
        if e.get('source', 'live') == 'live' and e.get('feature') == feature and e.get('kind') == 'phase_mark':
            modes.setdefault(e.get('memory_mode') or 'enabled', set()).add(e.get('phase'))
    return modes


def mode_section(feature, store_file=None):
    modes = run_modes(feature, store_file)
    L = ['', '## 6. Memory mode', '']
    if not modes:
        L.append('No phase marks recorded; this feature predates mode tracking.')
    else:
        for mode in sorted(modes):
            L.append(f"- {mode}: phases {', '.join(str(p) for p in sorted(p for p in modes[mode] if p is not None))}")
        if 'disabled' in modes and len(modes) == 1:
            L.append('\nMemory was disabled: nothing was retrieved, so sections 1-4 are empty by design.')
        elif len(modes) > 1:
            L.append('\nThis feature mixes enabled and disabled phases; do not use it for a with/without comparison.')
    L += ['', 'Cross-feature enabled vs disabled comparison: `token-comparison-report.md`.']
    return L


if __name__ == '__main__':
    print(write(int(sys.argv[1])))