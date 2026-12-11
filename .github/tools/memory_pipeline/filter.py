# Retain/Discard filter (design §4). Default is DISCARD: a candidate is kept only if a Retain rule matches AND no Discard rule fires.
# Returns {retain, code, reason}. Discard rules run first, in order, so unsafe content can never be rescued by a Retain rule.
import re

SECRETS = [r'AKIA[0-9A-Z]{16}', r'gh[pousr]_[A-Za-z0-9]{36,}', r'xox[baprs]-[A-Za-z0-9-]{10,}', r'\bsk-[A-Za-z0-9_-]{20,}',
           r'AIza[0-9A-Za-z_-]{35}', r'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}',
           r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----',
           r'(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*["\'][^"\'\s]{8,}["\']']
SAFE_EMAIL = re.compile(r'@(example\.(com|org|net)|test\.com|serviceforge\.(local|test))$', re.I)


def has_pii(t):
    emails = re.findall(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}', t)
    if any(not SAFE_EMAIL.search(e) for e in emails):
        return True
    if re.search(r'\+\d{1,3}[\s-]?\(?\d{2,5}\)?[\s-]?\d{3,5}[\s-]?\d{3,5}\b', t):
        return True
    if re.search(r'(?<![\d.])[6-9]\d{9}(?![\d.])', t):
        return True
    return False


RAW_OUTPUT = [r'\[(INFO|WARN|WARNING|ERROR|DEBUG)\]', r'^\s+at [\w.$]+\(.*\)', r'BUILD (SUCCESS|FAILURE)', r'\x1b\[[0-9;]*m',
              r'^\s*(npm|yarn) (WARN|ERR!)', r'^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}[.,\d]*\s+(INFO|WARN|ERROR|DEBUG|TRACE)',
              r'Tests run: \d+, Failures: \d+', r'^(Exception|Caused by): ']
CHATTER = re.compile(r"^\s*(sure|ok(ay)?|done|great|thanks|thank you|got it|let me|i('ll| will)|i('m| am) going to|here('s| is)|now i|alright|understood|no problem)\b", re.I)
TRANSIENT = re.compile(r'\b(currently running|in progress|todo:|next i will|working on|just ran|waiting for|retrying|listing files|started the server)\b', re.I)
HEDGE = re.compile(r'\b(maybe|i think|probably|not sure|might be|perhaps|i guess)\b', re.I)


def words(t):
    return len(re.findall(r'\S+', t))


def evaluate(c):
    t = c.get('text') or ''

    def D(code, reason):
        return {'retain': False, 'code': code, 'reason': reason}

    if any(re.search(p, t) for p in SECRETS):
        return D('D3', 'contains a secret')
    if has_pii(t):
        return D('D3', 'contains PII')
    if any(re.search(p, t, re.M) for p in RAW_OUTPUT):
        return D('D1', 'raw stdout/stderr/log/stack-trace')
    if words(t) < 8 or CHATTER.search(t):
        return D('D2', 'conversational chatter or too short to carry a fact')
    if TRANSIENT.search(t):
        return D('D4', 'transient task state')
    code_chars = sum(len(m) for m in re.findall(r'```[\s\S]*?```', t))
    if code_chars > len(t) * 0.6:
        return D('D6', 'mostly code — derivable from the repo; keep a pointer instead')
    if HEDGE.search(t) and not c.get('source_task'):
        return D('D8', 'hedged, unverified claim with no source task')
    type_tag = c.get('type_tag')
    if type_tag == 'decision' and re.search(r'(because|why|so that|rejected|instead of|trade-?off|decided|reason|did not|replaced|to account for)', t, re.I):
        return {'retain': True, 'code': 'R1', 'reason': 'decision with a stated reason'}
    if type_tag == 'fact' and (re.search(r'\d', t) or re.search(r'/api/|endpoint|constant|limit|threshold|buffer', t, re.I)):
        return {'retain': True, 'code': 'R2', 'reason': 'domain fact / constant / contract reused across features'}
    if type_tag == 'dependency' and re.search(r'(feature \d|depends|\bjob\b|booking)', t, re.I):
        return {'retain': True, 'code': 'R3', 'reason': 'cross-feature dependency'}
    if type_tag == 'bugfix' and re.search(r'root cause', t, re.I) and re.search(r'(fix|regression)', t, re.I):
        return {'retain': True, 'code': 'R4', 'reason': 'root-caused bug with fix/regression test'}
    if type_tag == 'convention' and re.search(r'(must|never|always|rule)', t, re.I):
        return {'retain': True, 'code': 'R5', 'reason': 'standing rule / convention'}
    return D('D0', 'no Retain rule matched (default is discard)')


IMPORTANCE = {'decision': 4, 'dependency': 4, 'fact': 4, 'convention': 4, 'bugfix': 3}   # §3 importance weighting (1-5)
