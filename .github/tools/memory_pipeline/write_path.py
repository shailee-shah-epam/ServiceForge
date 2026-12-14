#!/usr/bin/env python3
# WRITE PATH: candidate -> Retain/Discard filter -> summarise -> provenance tags -> embed -> store.
# CLI:  python write_path.py [--repo] [--transcript <jsonl>] [--source-task feature-1] [--namespace ns] [--dry-run] [--json]
import os
import sys
import json
import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg
from filter import evaluate, IMPORTANCE
from summarize import summarize
from embed import embed_text
from tokens import estimate
import store
import ledger
import extract


def ingest(candidates, namespace=None, dry_run=False, store_file=None):
    namespace = namespace or cfg.namespace()
    store_file = store_file or cfg.STORE_PATH
    report = []
    for c in candidates:
        verdict = evaluate(c)
        if not verdict['retain']:
            report.append({'title': c['title'], 'type_tag': c['type_tag'], 'outcome': 'discarded',
                            'code': verdict['code'], 'reason': verdict['reason']})
            continue
        summary = summarize(c['text'], cfg.MAX_SUMMARY_TOKENS)
        mem = {
            'namespace': namespace, 'scope': 'repo' if c.get('source_task') == 'repo' else 'feature',
            'type_tag': c['type_tag'], 'memory_class': cfg.MEMORY_CLASS[c['type_tag']], 'status': c.get('status') or 'active', 'source_task': c.get('source_task') or 'adhoc',
            'timestamp': datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z'),
            'event_date': c.get('event_date'),
            'title': c['title'], 'summary': summary, 'tokens': estimate(summary), 'pointer': c.get('pointer'),
            'importance': min(5, IMPORTANCE.get(c['type_tag'], 2) + (1 if c.get('pointer') and '.github/rules/' in c['pointer'] else 0)),
            'retain_rule': verdict['code'], 'vec': embed_text(f"{c['title']} {summary}"),
        }
        if dry_run:
            report.append({'title': c['title'], 'type_tag': c['type_tag'], 'outcome': 'would-add', 'code': verdict['code']})
            continue
        r = store.add(mem, store_file)
        report.append({'title': c['title'], 'type_tag': c['type_tag'], 'outcome': 'added' if r['outcome'] == 'added' else 'skipped',
                        'code': verdict['code'] if r['outcome'] == 'added' else r.get('code'), 'reason': r.get('reason'), 'id': r.get('id')})
    if not dry_run:
        ledger.append('write', {'namespace': namespace, 'added': sum(x['outcome'] == 'added' for x in report),
                                'skipped': sum(x['outcome'] == 'skipped' for x in report), 'discarded': sum(x['outcome'] == 'discarded' for x in report),
                                'items': [{k: x.get(k) for k in ('id', 'title', 'type_tag', 'outcome', 'code', 'reason')} for x in report]}, store_file)
    return report


def main():
    a = sys.argv[1:]

    def get(k):
        return a[a.index(k) + 1] if k in a else None

    ns = get('--namespace') or cfg.namespace()
    cands = []
    if '--repo' in a:
        cands += extract.all_repo_candidates()
    transcript = get('--transcript')
    if transcript:
        try:
            p = cfg.parts(ns)
            bm = __import__('re').search(r'(?:feature-?)(\d+)', p['branch'])
            default_task = os.environ.get('MEMORY_SOURCE_TASK') or (f'feature-{bm.group(1)}' if bm else 'adhoc')
            cands += extract.from_transcript(transcript, default_task)
        except Exception as e:
            if '--quiet' not in a:
                print(f'transcript unreadable: {e}', file=sys.stderr)
    source_task = get('--source-task')
    if source_task:
        cands = [c for c in cands if c.get('source_task') == source_task]
    report = ingest(cands, namespace=ns, dry_run='--dry-run' in a)
    if '--quiet' in a:
        return
    if '--json' in a:
        print(json.dumps({'namespace': ns, 'report': report}, indent=2))
        return
    print(f'namespace: {ns}')
    for r in report:
        reason = f"  — {r['reason']}" if r.get('reason') else ''
        print(f"{r['outcome']:<10} {str(r.get('code')):<3} {r['type_tag']:<10} {r['title']}{reason}")
    added = sum(1 for r in report if r['outcome'] == 'added')
    skipped = sum(1 for r in report if r['outcome'] == 'skipped')
    discarded = sum(1 for r in report if r['outcome'] == 'discarded')
    print(f'added {added}, skipped {skipped}, discarded {discarded}')


if __name__ == '__main__':
    main()
