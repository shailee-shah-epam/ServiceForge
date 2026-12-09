"""Shared helpers for ServiceForge hooks (Python, stdlib only, cross-platform)."""
import json
import os
import re
import sys


def read_input():
    try:
        return json.loads(sys.stdin.read() or '{}')
    except Exception:
        return {}


def project_dir(input_):
    return os.environ.get('CLAUDE_PROJECT_DIR') or input_.get('cwd') or os.getcwd()


def block(msg):
    sys.stderr.write(f'BLOCKED by ServiceForge guardrail: {msg}\n')
    sys.exit(2)


# ---- Secret patterns (API keys, JWTs, PEM keys, cloud creds) ----
SECRET_PATTERNS = [
    ('AWS access key', re.compile(r'AKIA[0-9A-Z]{16}')),
    ('GitHub token', re.compile(r'gh[pousr]_[A-Za-z0-9]{36,}')),
    ('Slack token', re.compile(r'xox[baprs]-[A-Za-z0-9-]{10,}')),
    ('LLM/API secret key (sk-...)', re.compile(r'\bsk-[A-Za-z0-9_-]{20,}')),
    ('Google API key', re.compile(r'AIza[0-9A-Za-z_-]{35}')),
    ('JWT', re.compile(r'eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}')),
    ('PEM private key', re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA |PGP )?PRIVATE KEY-----')),
]
# Hard-coded credential assignment (only used when scanning code being written)
CREDENTIAL_ASSIGN = re.compile(
    r'(password|passwd|secret|api[_-]?key|access[_-]?token|auth[_-]?token)\s*[:=]\s*["\'][^"\'\s]{8,}["\']',
    re.IGNORECASE,
)


def find_secret(text, include_assign=False):
    for name, pattern in SECRET_PATTERNS:
        if pattern.search(text):
            return name
    if include_assign and CREDENTIAL_ASSIGN.search(text):
        return 'hard-coded credential assignment'
    return None


# ---- PII patterns ----
SAFE_EMAIL_DOMAINS = re.compile(r'@(example\.(com|org|net)|test\.com|serviceforge\.(local|test)|noreply\..*)$', re.IGNORECASE)
EMAIL_RE = re.compile(r'[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}')
CARD_RE = re.compile(r'\b(?:\d[ -]?){13,19}\b')
PHONE_RE1 = re.compile(r'\+\d{1,3}[\s-]?\(?\d{2,5}\)?[\s-]?\d{3,5}[\s-]?\d{3,5}\b')
PHONE_RE2 = re.compile(r'\(\d{3}\)\s?\d{3}-\d{4}|\b\d{3}-\d{3}-\d{4}\b')
PHONE_RE3 = re.compile(r'(?<![\d.])[6-9]\d{9}(?![\d.])')


def luhn(num):
    d = re.sub(r'\D', '', num)
    if len(d) < 13 or len(d) > 19:
        return False
    total = 0
    alt = False
    for ch in reversed(d):
        n = int(ch)
        if alt:
            n *= 2
            if n > 9:
                n -= 9
        total += n
        alt = not alt
    return total % 10 == 0


def find_pii(text):
    emails = EMAIL_RE.findall(text)
    if any(not SAFE_EMAIL_DOMAINS.search(e) for e in emails):
        return 'email address'
    cards = CARD_RE.findall(text)
    if any(luhn(c) for c in cards):
        return 'payment card number'
    if PHONE_RE1.search(text) or PHONE_RE2.search(text) or PHONE_RE3.search(text):
        return 'phone number'
    return None


# ---- Approval gates ----
def active_feature(dir_):
    try:
        with open(os.path.join(dir_, 'pipeline/state/active-feature.json'), 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def approvals_file(dir_, n):
    return os.path.join(dir_, f'pipeline/approvals/feature-{n}-approvals.md')


# Last row for the gate wins, so a later REJECTED overrides an earlier APPROVED.
def gate_status(dir_, n, gate):
    try:
        with open(approvals_file(dir_, n), 'r', encoding='utf-8') as f:
            txt = f.read()
    except Exception:
        return 'MISSING'
    rows = re.findall(rf'^\|\s*{re.escape(gate)}\s*\|\s*(APPROVED|REJECTED)\s*\|', txt, re.MULTILINE)
    return rows[-1] if rows else 'PENDING'
