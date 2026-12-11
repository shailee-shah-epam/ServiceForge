# Append-only usage ledger (JSON lines) next to the store: one record per retrieval, ingest run, or status update.
# It is the data source for "memory retrieved / skipped / updated / actual tokens" in the audit. Never raises: a ledger failure must not block an agent.
import os
import sys
import json
import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg


def path(store_file=None):
    return os.path.join(os.path.dirname(os.path.abspath(store_file or cfg.STORE_PATH)), 'usage-log.jsonl')


def append(kind, record, store_file=None):
    try:
        rec = {'ts': datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z'), 'kind': kind,
               'source': os.environ.get('MEMORY_LEDGER_SOURCE', 'live')}
        rec.update(record)
        p = path(store_file)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'a', encoding='utf8') as f:
            f.write(json.dumps(rec) + '\n')
    except Exception:
        pass


def read(store_file=None):
    try:
        with open(path(store_file), 'r', encoding='utf8') as f:
            return [json.loads(l) for l in f if l.strip()]
    except Exception:
        return []
