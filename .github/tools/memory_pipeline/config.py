# Central configuration for the memory pipeline. Every number here is specified in memory/memory-architecture.md (section noted).
import os
import subprocess
from pathlib import Path

ROOT = Path(os.environ.get('CLAUDE_PROJECT_DIR') or Path(__file__).resolve().parents[3])


def git_branch():
    try:
        return subprocess.run(['git', 'branch', '--show-current'], cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, check=True).stdout.decode().strip()
    except Exception:
        return ''


# §5 Namespace scoping: repo:branch:env
def namespace(over=None):
    over = over or {}
    repo = (over.get('repo') or os.environ.get('MEMORY_REPO') or ROOT.name).lower()
    branch = over.get('branch') or os.environ.get('MEMORY_BRANCH') or git_branch() or 'main'
    env = over.get('env') or os.environ.get('SF_ENV') or 'dev'
    return f'{repo}:{branch}:{env}'


def parts(ns):
    segs = ns.split(':')
    repo = segs[0]
    env = segs[-1]
    branch = ':'.join(segs[1:-1])
    return {'repo': repo, 'branch': branch, 'env': env}


# §5 Read chain: own namespace, then the same repo's main branch in the same env. Nothing else is ever readable.
def read_chain(ns):
    p = parts(ns)
    chain = [ns, f"{p['repo']}:main:{p['env']}"]
    seen = []
    for c in chain:
        if c not in seen:
            seen.append(c)
    return seen


STORE_PATH = Path(os.environ.get('MEMORY_STORE') or (ROOT / 'memory' / 'memory_store.json'))
TOKEN_CEILING = int(os.environ.get('MEMORY_TOKEN_CEILING', '500'))   # §7 hard ceiling per injection
SESSION_CEILING = 2000                                               # §7 cumulative ceiling per session
MAX_ITEMS = 5                                                        # §7
MAX_SUMMARY_TOKENS = 110                                             # §3 write-time summary cap
SHORT_SUMMARY_TOKENS = 40                                            # §7 progressive-disclosure level 1
MIN_RELEVANCE = 0.15                                                 # §6 relevance gate
HALF_LIFE_DAYS = 30                                                  # §6 recency half-life
WEIGHTS = {'relevance': 0.55, 'recency': 0.25, 'importance': 0.20}   # §6
STATUS_FACTOR = {'active': 1.0, 'resolved': 0.8, 'superseded': 0}    # §6
NEAR_DUP_COSINE = 0.93                                               # §4 D5b
CHARS_PER_TOKEN = 3.5                                                # §7 conservative: real English is ~4 chars/token, so we over-count
EMBEDDER = 'hash-ngram-64-v1'
