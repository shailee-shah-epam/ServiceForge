import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import config as cfg
import extract
import ledger
import store
import token_report
from read_path import retrieve
from write_path import ingest


AGENTS = tuple(cfg.AGENT_BUDGETS)


def cell(value):
    return str(value).replace('|', '/').replace('\r', ' ').replace('\n', ' ')


def write_audit(markdown):
    directory = Path(cfg.STORE_PATH).parent
    directory.mkdir(parents=True, exist_ok=True)
    canonical = directory / 'memory-audit-report.md'
    if canonical.exists():
        previous = canonical.read_text(encoding='utf-8')
        marker = '\n## Historical snapshot:'
        if marker in previous:
            markdown += marker + previous.split(marker, 1)[1]
    legacy = [directory / name for name in ('memory_audit.md', 'memory_audit.json')]
    for path in legacy:
        if path.exists() and path.read_text(encoding='utf-8').strip():
            markdown += f'\n## Historical snapshot: {path.name}\n\nNot current verification evidence.\n\n' + path.read_text(encoding='utf-8') + '\n'
    path = directory / 'memory-audit-report.md'
    temporary = path.with_name(f'{path.name}.{os.getpid()}.tmp')
    try:
        temporary.write_text(markdown, encoding='utf-8')
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    for path in legacy:
        path.unlink(missing_ok=True)


def report():
    events = [event for event in ledger.read() if event.get('source', 'live') == 'live']
    reads = [event for event in events if event.get('kind') == 'read']
    comparable = [event for event in reads if event.get('baseline_method') == 'full rendered readable store']
    memory_tokens = sum(event.get('tokens', 0) for event in reads)
    selected = sum(event.get('tokens', 0) for event in comparable)
    baseline = sum(event.get('baseline_tokens', 0) for event in comparable)
    lines = ['# Memory Usage Report', '',
             f'Generated: {datetime.now(timezone.utc).isoformat()}', '',
             'Token counts are character-based estimates of generated context, not confirmed agent consumption, model tokenizer or billed usage. '
             'The full-store baseline is a hypothetical context load, not a measured run without memory.', '',
             f'Live retrieval events: {len(reads)}. Generated memory tokens (estimated): {memory_tokens}.', '',
             f'Comparable rendered-block events: {len(comparable)}. With memory: {selected}; hypothetical full-store: {baseline}; '
             f'estimated context reduction: {baseline - selected} tokens. Actual provider usage and cost: unavailable.', '',
             'These estimates do not demonstrate meaningful savings. Standalone debugging probes are not feature runs or measured '
             'without-memory comparisons; their totals must not be presented as production efficiency or billed savings.', '',
             'Historical entries without a baseline method used summary-only estimates and are excluded from the comparable totals. '
             'Memory IDs are displayed directly from the ledger for traceability.', '',
             '| Time | Agent | Feature | Retrieved memory | Skipped memory and reason | Memory tokens (estimated) | Full readable store / legacy baseline (estimated; see method) | Baseline method |',
             '|---|---|---|---|---|---:|---:|---|']
    for event in events:
        if event.get('kind') != 'read':
            continue
        retrieved = '; '.join(item.get('id') or '-' for item in event.get('retrieved', [])) or '-'
        skipped = '; '.join(f"{item.get('id') or '-'} ({item.get('reason', '')})" for item in event.get('skipped', [])) or '-'
        lines.append(f"| {event.get('ts', '')} | {event.get('agent', '')} | {event.get('feature', '')} | "
                     f"{cell(retrieved)} | {cell(skipped)} | {event.get('tokens', 0)} | "
                     f"{event.get('baseline_tokens', 'unavailable')} | {event.get('baseline_method', 'legacy summary-only')} |")
    lines.extend(['', '## Writes and updates', ''])
    for event in events:
        if event.get('kind') == 'write':
            lines.append(f"- {event.get('ts')}: added {event.get('added', 0)}, skipped {event.get('skipped', 0)}, "
                         f"discarded {event.get('discarded', 0)}; " +
                         '; '.join(cell(f"{item.get('id') or '-'}: {item.get('outcome')} ({item.get('reason') or item.get('code') or '-'})")
                                   for item in event.get('items', [])))
        elif event.get('kind') == 'update':
            lines.append(f"- {event.get('ts')}: {cell(event.get('id') or '-')}{event.get('from')} -> {event.get('to')}")
    path = Path(cfg.STORE_PATH).parent / 'memory-usage-report.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines).rstrip() + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('start', 'finish', 'complete', 'report', 'usage'))
    parser.add_argument('feature', type=int, nargs='?')
    parser.add_argument('phase', type=int, choices=range(1, 9), nargs='?')
    parser.add_argument('context', nargs='?', default='')
    parser.add_argument('--input-tokens', type=int)
    parser.add_argument('--output-tokens', type=int)
    parser.add_argument('--source', default='manual')
    args = parser.parse_args()
    disabled = cfg.memory_disabled()
    if args.action != 'report' and (args.feature is None or args.phase is None):
        parser.error('feature and phase are required for lifecycle transitions')

    if args.action == 'complete' and args.phase != 8:
        parser.error('completion is only valid after Phase 8 publication')
    if args.action == 'complete':
        try:
            state = json.loads((Path(cfg.ROOT) / 'pipeline/state/orchestration-progress.json').read_text(encoding='utf-8'))
            publication = state['features'][str(args.feature)]['phases'][7]
            if publication.get('status') != 'completed' or not publication.get('publicationUrl'):
                raise ValueError('publication is not saved')
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            parser.error(f'completion requires saved publication state: {error}')
    if disabled and args.action in ('start', 'finish', 'complete'):
        print(f'Memory {args.action}: retrieval and indexing skipped (SF_MEMORY_DISABLED); reports still generated', file=sys.stderr)
    if args.action in ('start', 'finish', 'complete'):
        ledger.append('phase_mark', {'agent': AGENTS[args.phase - 1], 'feature': args.feature, 'phase': args.phase,
                                     'action': args.action, 'memory_mode': cfg.memory_mode()})
    if args.action == 'start':
        if not disabled:
            if not store.list_():
                ingest(extract.all_repo_candidates())
            result = retrieve(prompt=args.context, feature=args.feature, agent=AGENTS[args.phase - 1])
            if result['injection']:
                print(result['injection'])
    elif args.action in ('finish', 'complete'):
        if not disabled:
            ingest(extract.all_repo_candidates())
    elif args.action == 'usage':
        ledger.append('agent_usage', {'agent': AGENTS[args.phase - 1], 'feature': args.feature, 'phase': args.phase,
                                      'input_tokens': args.input_tokens, 'output_tokens': args.output_tokens,
                                      'usage_source': args.source, 'memory_mode': cfg.memory_mode()})
    report()
    if args.action in ('start', 'finish', 'complete', 'usage'):
        try:
            token_report.write(args.feature, 'final' if args.action == 'complete' else 'in progress')
        except Exception as error:                   # never block the pipeline, never write to stdout (the block is parsed from it)
            print(f'Token report unavailable: {error}', file=sys.stderr)
        try:
            import token_compare
            token_compare.write()
        except Exception as error:
            print(f'Token comparison unavailable: {error}', file=sys.stderr)
    if args.action == 'complete':
        # The audit validates the tooling, so it must run with memory enabled even if this run was disabled.
        env = {key: value for key, value in os.environ.items() if key != 'SF_MEMORY_DISABLED'}
        result = subprocess.run([sys.executable, str(Path(__file__).parent / 'validate/audit.py')], env=env)
        return result.returncode
    return 0


if __name__ == '__main__':
    sys.exit(main())