# JSON-file memory store with provenance, namespaces, atomic writes and a lock file. Interface is deliberately small
# (load/add/list/set_status) so it can be swapped for Postgres + pgvector without touching the write/read paths.
import os
import sys
import json
import time
import hashlib
import datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config as cfg
import ledger
from embed import cosine

TYPES = ['decision', 'fact', 'bugfix', 'dependency', 'convention']
STATUSES = ['active', 'resolved', 'superseded']


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat().replace('+00:00', 'Z')


def load(file=None):
    file = file or cfg.STORE_PATH
    try:
        with open(file, 'r', encoding='utf8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {'meta': {'schema_version': 2, 'embedder': cfg.EMBEDDER, 'vector': {'field': 'vec', 'dim': 64, 'metric': 'cosine', 'normalized': True},
                     'created': _now_iso()}, 'memories': []}


def with_lock(file, fn):
    os.makedirs(os.path.dirname(os.path.abspath(file)), exist_ok=True)
    lock = str(file) + '.lock'
    fd = None
    for _ in range(100):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            break
        except FileExistsError:
            try:
                if time.time() - os.stat(lock).st_mtime > 10:
                    os.unlink(lock)   # stale lock
            except OSError:
                pass
            time.sleep(0.02)
    if fd is None:
        raise RuntimeError('could not acquire store lock')
    try:
        return fn()
    finally:
        os.close(fd)
        try:
            os.unlink(lock)
        except OSError:
            pass


def save(db, file=None):   # atomic: write temp then rename
    file = file or cfg.STORE_PATH
    os.makedirs(os.path.dirname(file), exist_ok=True)
    db['meta']['updated'] = _now_iso()
    tmp = f'{file}.{os.getpid()}.tmp'
    with open(tmp, 'w', encoding='utf8') as f:
        f.write(json.dumps(db, indent=2) + '\n')
    os.replace(tmp, file)


def hash_of(ns, type_tag, text):
    norm = ' '.join(text.lower().split())
    return hashlib.sha1(f'{ns}|{type_tag}|{norm}'.encode('utf8')).hexdigest()


# Adds one fully-formed memory. Returns {outcome:'added'|'skipped', code, id}. Namespace is mandatory: there is no global write.
def add(mem, file=None):
    file = file or cfg.STORE_PATH
    for k in ['namespace', 'type_tag', 'status', 'source_task', 'timestamp', 'summary', 'vec']:
        if not mem.get(k):
            raise ValueError(f'memory missing required provenance field: {k}')
    if mem['type_tag'] not in TYPES:
        raise ValueError(f"bad type_tag {mem['type_tag']}")
    if mem['status'] not in STATUSES:
        raise ValueError(f"bad status {mem['status']}")
    if mem.get('memory_class') and mem['memory_class'] not in cfg.PERSISTED_CLASSES:
        raise ValueError(f"memory_class {mem['memory_class']} is not persisted (working memory never is)")

    def do():
        db = load(file)
        mem['content_hash'] = hash_of(mem['namespace'], mem['type_tag'], mem['summary'])
        mem['id'] = 'mem_' + mem['content_hash'][:10]
        mem['fingerprint'] = fingerprint_of(mem['type_tag'], mem['summary'])
        if any(m['id'] == mem['id'] for m in db['memories']):
            return {'outcome': 'skipped', 'code': 'D5', 'reason': 'exact duplicate in this namespace', 'id': mem['id']}
        visible = set(cfg.read_chain(mem['namespace'])) - {mem['namespace']}   # NEW: D5c
        twin = next((m for m in db['memories'] if m['namespace'] in visible and m['status'] != 'superseded'
                     and m['type_tag'] == mem['type_tag']
                     and (m.get('fingerprint') or fingerprint_of(m['type_tag'], m['summary'])) == mem['fingerprint']), None)
        if twin:
            return {'outcome': 'skipped', 'code': 'D5c', 'id': twin['id'],
                    'reason': f"already stored in {twin['namespace']} as {twin['id']}"}
        near = next((m for m in db['memories'] if m['namespace'] == mem['namespace'] and m['type_tag'] == mem['type_tag']
                     and m['status'] != 'superseded' and cosine(m['vec'], mem['vec']) >= cfg.NEAR_DUP_COSINE), None)
        if near:
            return {'outcome': 'skipped', 'code': 'D5b', 'reason': f"near-duplicate of {near['id']}", 'id': mem['id']}
        db['memories'].append(mem)
        save(db, file)
        return {'outcome': 'added', 'id': mem['id']}

    return with_lock(file, do)


def set_status(id_, status, file=None):
    file = file or cfg.STORE_PATH

    def do():
        db = load(file)
        m = next((x for x in db['memories'] if x['id'] == id_), None)
        if not m:
            return False
        old = m['status']
        m['status'] = status
        save(db, file)
        ledger.append('update', {'id': id_, 'title': m.get('title'), 'summary': m.get('summary'), 'pointer': m.get('pointer'),
                     'field': 'status', 'from': old, 'to': status}, file)
        return True

    return with_lock(file, do)

def fingerprint_of(type_tag, text):
    norm = ' '.join((text or '').lower().split())
    return hashlib.sha1(f'{type_tag}|{norm}'.encode('utf8')).hexdigest()


def list_(file=None):
    return load(file or cfg.STORE_PATH)['memories']
