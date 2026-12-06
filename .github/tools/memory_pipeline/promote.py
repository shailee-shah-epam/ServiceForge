#!/usr/bin/env python3
# Promotion on merge: copy active/resolved memories from a branch namespace into main (design §5). Idempotent; never copies superseded items.
import os
import sys
import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg
import store


def promote(from_ns, to_ns, store_file=None):
    store_file = store_file or cfg.STORE_PATH
    out = {'promoted': 0, 'skipped': 0}
    for m in [x for x in store.list_(store_file) if x['namespace'] == from_ns and x['status'] != 'superseded']:
        copy = dict(m)
        copy['namespace'] = to_ns
        copy['promoted_from'] = from_ns
        copy['timestamp'] = datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')
        copy.pop('id', None)
        copy.pop('content_hash', None)
        r = store.add(copy, store_file)
        if r['outcome'] == 'added':
            out['promoted'] += 1
        else:
            out['skipped'] += 1
    return out


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) < 2:
        print('usage: promote.py <from-ns> <to-ns>', file=sys.stderr)
        sys.exit(1)
    print(promote(args[0], args[1]))
