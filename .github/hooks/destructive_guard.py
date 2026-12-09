#!/usr/bin/env python3
"""PreToolUse(Bash): block destructive commands; protect the approvals log from agent edits."""
import re
import sys

from lib import read_input, block

input_ = read_input()
if input_.get('tool_name') != 'Bash':
    sys.exit(0)
cmd = (input_.get('tool_input') or {}).get('command') or ''

RULES = [
    (re.compile(r'\brm\s+(-[a-zA-Z]*r[a-zA-Z]*f|-[a-zA-Z]*f[a-zA-Z]*r|--recursive\b.*--force|--force\b.*--recursive)\b'), 'rm -rf (recursive force delete)'),
    (re.compile(r'\b(Remove-Item|rd|rmdir|del)\b[^\n]*(-Recurse|/s)\b[^\n]*(-Force|/q)\b', re.IGNORECASE), 'recursive force delete (Windows)'),
    (re.compile(r'\bgit\s+push\b[^\n]*(\s--force\b|\s--force-with-lease\b|\s-f\b|\s\+\S+)'), 'force-push'),
    (re.compile(r'\bgit\s+push\b[^\n]*\b(origin\s+)?(main|master)\b'), 'direct push to main/master'),
    (re.compile(r'\bgit\s+reset\s+--hard\b'), 'git reset --hard'),
    (re.compile(r'\bgit\s+clean\s+-[a-zA-Z]*f'), 'git clean -f'),
    (re.compile(r'\bgit\s+(checkout|restore)\s+(--\s+)?\.(\s|$)'), 'discarding all working-tree changes'),
    (re.compile(r'\bgit\b[^\n]*--no-verify\b'), 'skipping git hooks (--no-verify)'),
    (re.compile(r'\bDROP\s+(TABLE|DATABASE|SCHEMA)\b', re.IGNORECASE), 'DROP TABLE/DATABASE/SCHEMA'),
    (re.compile(r'\bTRUNCATE\s+TABLE\b', re.IGNORECASE), 'TRUNCATE TABLE'),
    (re.compile(r'\bDELETE\s+FROM\s+\w+\s*(;|$)', re.IGNORECASE), 'DELETE without WHERE'),
    (re.compile(r'\bchmod\s+-R\s+777\b'), 'chmod -R 777'),
    (re.compile(r'\b(curl|wget)\b[^\n|]*\|\s*(sudo\s+)?(sh|bash)\b'), 'pipe-to-shell download'),
]
for pattern, label in RULES:
    if pattern.search(cmd):
        block(f'destructive command detected: {label}. Ask the human; do not retry with a variant.')

# Approval log is human-only (written by the prompt-guard hook from a typed "approve HG-n").
if re.search(r'pipeline[\\/]approvals', cmd) and re.search(r'(>>?|\btee\b|\bsed\s+-i|\bmv\b|\bcp\b|\brm\b|Out-File|Set-Content|Add-Content|\bdel\b)', cmd):
    block('agents may not modify pipeline/approvals/. Ask the human to type "approve HG-n".')
sys.exit(0)
