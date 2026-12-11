#!/usr/bin/env python3
# python consolidate.py [--apply]   Marks non-main copies of content that main already holds as superseded (dedupe, never delete).
import os, sys, shutil, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg, store, ledger
from embed import cosine


def plan(memories):
    live = [m for m in memories if m['status'] != 'superseded']
    fp = lambda m: m.get('fingerprint') or store.fingerprint_of(m['type_tag'], m['summary'])
    out = []
    for m in live:
        p = cfg.parts(m['namespace'])
        if p['branch'] == 'main':
            continue
        main_ns = f"{p['repo']}:main:{p['env']}"
        twin = next((w for w in live if w['namespace'] == main_ns and w['type_tag'] == m['type_tag']
                     and (fp(w) == fp(m) or cosine(w['vec'], m['vec']) >= cfg.CROSS_NS_DUP_COSINE)), None)
        if twin:
            out.append((m['id'], twin['id']))
    return out


def apply(file=None):
    file = file or cfg.STORE_PATH

    def do():
        db = store.load(file)
        for m in db['memories']:
            m.setdefault('fingerprint', store.fingerprint_of(m['type_tag'], m['summary']))
        changes = plan(db['memories'])
        by_id = {m['id']: m for m in db['memories']}
        for loser, winner in changes:
            m = by_id[loser]
            old, m['status'] = m['status'], 'superseded'
            m['superseded_by'], m['superseded_reason'] = winner, 'cross-namespace duplicate'
            ledger.append('update', {'id': loser, 'title': m.get('title'), 'pointer': m.get('pointer'), 'field': 'status',
                                     'from': old, 'to': 'superseded', 'reason': f'duplicate of {winner}'}, file)
        store.save(db, file)
        return changes

    return store.with_lock(file, do)


if __name__ == '__main__':
    file = cfg.STORE_PATH
    if '--apply' in sys.argv:
        shutil.copy2(file, f"{file}.bak-{datetime.datetime.now():%Y%m%d%H%M%S}")
        done = apply(file)
        print(f'superseded {len(done)} duplicate(s)')
        for loser, winner in done:
            print(f'  {loser} -> kept {winner}')
    else:
        db = store.load(file)
        for loser, winner in plan(db['memories']):
            print(f'would supersede {loser} (kept {winner})')
        print('dry run; pass --apply to write')