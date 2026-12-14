#!/usr/bin/env python3
# Cross-feature memory on/off token comparison. READ-ONLY on the ledger; writes <store dir>/token-comparison-report.md atomically.
# CLI: python token_compare.py
import os, sys
from datetime import datetime, timezone
from pathlib import Path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg, ledger


def pct(part, whole):
    return f'{100 * part / whole:+.0f}%' if whole else 'n/a'


def collect(store_file=None):
    usage, reads, skipped = {}, {}, 0
    for e in ledger.read(store_file):
        if e.get('source', 'live') != 'live':
            continue
        agent = e.get('agent') or 'hook'
        if e.get('kind') == 'agent_usage':
            if e.get('input_tokens') is None or e.get('output_tokens') is None:
                continue
            mode = e.get('memory_mode') or 'unrecorded'
            u = usage.setdefault((agent, mode), dict(n=0, inp=0, out=0, feats=set(), src=set()))
            u['n'] += 1
            u['inp'] += e['input_tokens']
            u['out'] += e['output_tokens']
            u['feats'].add(e.get('feature'))
            u['src'].add(e.get('usage_source', 'manual'))
        elif e.get('kind') == 'read':
            r = reads.setdefault(agent, dict(n=0, tok=0))
            r['n'] += 1
            r['tok'] += e.get('tokens', 0)
    return usage, reads


def render(store_file=None):
    usage, reads = collect(store_file)
    agents = [a for a in cfg.AGENT_BUDGETS if any(k[0] == a for k in usage)] + \
             sorted({k[0] for k in usage if k[0] not in cfg.AGENT_BUDGETS})
    L = ['# Memory enabled vs disabled: token comparison', '', f'Generated: {datetime.now(timezone.utc).isoformat()}', '',
         'Source: agent-reported usage recorded with `lifecycle.py usage` (values are supplied by the caller and not verified). '
         'Estimated memory-injection tokens are character estimates, shown only for context. Runs are different features, so this is '
         'indicative, not a controlled experiment; use similar-sized features and read small samples with caution.', '',
         '## 1. Agent-reported usage by mode', '']
    if not usage:
        L += ['Unavailable: no usage was recorded. Record it per phase with '
              '`lifecycle.py usage FEATURE PHASE --input-tokens N --output-tokens M --source provider`.']
        return '\n'.join(L) + '\n'
    L += ['| Agent | Mode | Reports | Features | Avg input | Avg output | Avg total | Source |', '|---|---|---:|---:|---:|---:|---:|---|']
    for a in agents:
        for mode in ('enabled', 'disabled', 'unrecorded'):
            u = usage.get((a, mode))
            if u:
                L.append(f"| {a} | {mode} | {u['n']} | {len(u['feats'])} | {u['inp'] / u['n']:.0f} | {u['out'] / u['n']:.0f} | "
                         f"{(u['inp'] + u['out']) / u['n']:.0f} | {', '.join(sorted(u['src']))} |")
    L += ['', '`unrecorded` = usage recorded before mode tracking; excluded from the comparison below.', '',
          '## 2. Difference (enabled minus disabled, average total tokens per agent)', '',
          '| Agent | Enabled | Disabled | Difference | % | Est. memory injected (enabled, avg/read) |', '|---|---:|---:|---:|---:|---:|']
    rows = 0
    for a in agents:
        on, off = usage.get((a, 'enabled')), usage.get((a, 'disabled'))
        if not (on and off):
            continue
        avg_on, avg_off = (on['inp'] + on['out']) / on['n'], (off['inp'] + off['out']) / off['n']
        r = reads.get(a)
        L.append(f"| {a} | {avg_on:.0f} | {avg_off:.0f} | {avg_on - avg_off:+.0f} | {pct(avg_on - avg_off, avg_off)} | "
                 f"{(r['tok'] / r['n']):.0f} |" if r else f"| {a} | {avg_on:.0f} | {avg_off:.0f} | {avg_on - avg_off:+.0f} | {pct(avg_on - avg_off, avg_off)} | n/a |")
        rows += 1
    if not rows:
        L.append('| (no agent has usage recorded in both modes yet) | | | | | |')
    L += ['', 'A negative difference means fewer tokens with memory enabled. Injected memory adds input tokens, so any saving has to come '
          'from the agent doing less work elsewhere; this report cannot attribute the cause.']
    return '\n'.join(L).rstrip() + '\n'


def write(store_file=None):
    path = Path(store_file or cfg.STORE_PATH).parent / 'token-comparison-report.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    try:
        tmp.write_text(render(store_file), encoding='utf-8')
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    return path


if __name__ == '__main__':
    print(write())