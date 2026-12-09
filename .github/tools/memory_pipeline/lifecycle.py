import argparse
from datetime import datetime, timezone
from pathlib import Path

import config as cfg
import extract
import ledger
import store
from read_path import retrieve
from write_path import ingest


AGENTS = tuple(cfg.AGENT_BUDGETS)


def report():
    events = [event for event in ledger.read() if event.get('source') == 'live']
    lines = ['# Memory Usage Audit', '',
             f'Generated: {datetime.now(timezone.utc).isoformat()}', '',
             'Token counts are character-based estimates of generated context, not confirmed agent consumption, model tokenizer or billed usage. '
             'The full-store baseline is a hypothetical context load, not a measured run without memory.', '',
             '| Time | Agent | Feature | Retrieved | Skipped | Memory tokens (estimated) | Full readable store (estimated) |',
             '|---|---|---|---|---|---:|---:|']
    for event in events:
        if event.get('kind') != 'read':
            continue
        retrieved = ', '.join(str(item.get('id', '')) for item in event.get('retrieved', [])) or '-'
        skipped = ', '.join(f"{item.get('id', '-')} ({item.get('reason', '')})" for item in event.get('skipped', [])) or '-'
        lines.append(f"| {event.get('ts', '')} | {event.get('agent', '')} | {event.get('feature', '')} | "
                     f"{retrieved} | {skipped.replace('|', '/')} | {event.get('tokens', 0)} | "
                     f"{event.get('baseline_tokens', 'unavailable')} |")
    lines.extend(['', '## Writes and updates', ''])
    for event in events:
        if event.get('kind') == 'write':
            lines.append(f"- {event.get('ts')}: added {event.get('added', 0)}, skipped {event.get('skipped', 0)}, "
                         f"discarded {event.get('discarded', 0)}; " +
                         ', '.join(f"{item.get('id') or item.get('title')}: {item.get('outcome')}"
                                   for item in event.get('items', [])))
        elif event.get('kind') == 'update':
            lines.append(f"- {event.get('ts')}: {event.get('id')} {event.get('from')} -> {event.get('to')}")
    path = Path(cfg.STORE_PATH).parent / 'memory-usage-report.md'
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('start', 'finish'))
    parser.add_argument('feature', type=int)
    parser.add_argument('phase', type=int, choices=range(1, 9))
    parser.add_argument('context', nargs='?', default='')
    args = parser.parse_args()
    if args.action == 'start':
        if not store.list_():
            ingest(extract.all_repo_candidates())
        result = retrieve(prompt=args.context, feature=args.feature, agent=AGENTS[args.phase - 1])
        if result['injection']:
            print(result['injection'])
    else:
        ingest(extract.all_repo_candidates())
    report()


if __name__ == '__main__':
    main()