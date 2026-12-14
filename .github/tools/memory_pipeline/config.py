# Central configuration for the memory pipeline. Every number here is specified in memory/memory-architecture.md (section noted).
import os
import subprocess
from pathlib import Path

ROOT = Path(os.environ.get('PROJECT_DIR') or Path(__file__).resolve().parents[3])

def memory_disabled():
    return os.environ.get('SF_MEMORY_DISABLED', '').strip().lower() in ('1', 'true', 'yes', 'on')


def memory_mode():
    return 'disabled' if memory_disabled() else 'enabled'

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


# Common store: lives in pipeline/memory/ next to memory-architecture.md, shared by every feature and agent (§2).
STORE_PATH = Path(os.environ.get('MEMORY_STORE') or (ROOT / 'pipeline' / 'memory' / 'memory_store.json'))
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
CROSS_NS_DUP_COSINE = float(os.environ.get('MEMORY_CROSS_NS_DUP_COSINE', NEAR_DUP_COSINE))  # read-time twin threshold


# §3 Memory classes. type_tag (what the item is) -> memory_class (how the pipeline treats it).
# 'working' is deliberately absent: working memory is per-session scratch (hook session ledger, the injected block) and is never persisted.
MEMORY_CLASSES = ['semantic', 'episodic', 'procedural', 'working']
PERSISTED_CLASSES = ['semantic', 'episodic', 'procedural']
MEMORY_CLASS = {'fact': 'semantic', 'dependency': 'semantic', 'decision': 'episodic', 'bugfix': 'episodic', 'convention': 'procedural'}

# §7 Per-agent budgets. `memory` = hard ceiling on ONE injection for that agent (enforced by read_path --agent; always <= TOKEN_CEILING).
# `total_context` = PROPOSED whole-invocation budget (prompt + artifacts + memory + output). It is advisory: this pipeline cannot see model usage,
# so only the memory share is enforced in code. Values are uncalibrated starting points. Rule: memory <= 5% of total_context.
AGENT_BUDGETS = {
    'ba-agent':                {'phase': 1, 'memory': 300, 'total_context': 12000},
    'architect-agent':         {'phase': 2, 'memory': 500, 'total_context': 20000},
    'design-reviewer-agent':   {'phase': 3, 'memory': 400, 'total_context': 14000},
    'planner-agent':           {'phase': 4, 'memory': 500, 'total_context': 16000},
    'developer-agent':         {'phase': 5, 'memory': 500, 'total_context': 30000},
    'tester-agent':            {'phase': 6, 'memory': 400, 'total_context': 24000},
    'review-agent':            {'phase': 7, 'memory': 400, 'total_context': 18000},
    'pr-generator-agent':      {'phase': 8, 'memory': 250, 'total_context': 8000},
}


def agent_key(name):
    n = (name or '').strip().lower()
    if n in AGENT_BUDGETS:
        return n
    if n + '-agent' in AGENT_BUDGETS:
        return n + '-agent'
    raise ValueError(f'unknown agent {name!r}; expected one of {", ".join(AGENT_BUDGETS)}')


def agent_ceiling(name):
    return min(AGENT_BUDGETS[agent_key(name)]['memory'], TOKEN_CEILING)
