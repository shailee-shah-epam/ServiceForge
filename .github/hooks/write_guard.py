#!/usr/bin/env python3
"""PreToolUse(Write|Edit|MultiEdit):
 1. Secrets never written to files.            2. No logging of email/phone/payment data.
 3. Approvals log is human-only.               4. Phase gate: no app-code edits until HG-3 (plan) is approved
    while a pipeline feature is active."""
import os
import re
import sys

from lib import read_input, project_dir, block, find_secret, active_feature, gate_status

input_ = read_input()
t = input_.get('tool_name')
if t not in ('Write', 'Edit', 'MultiEdit'):
    sys.exit(0)

ti = input_.get('tool_input') or {}
dir_ = project_dir(input_)
file_path = ti.get('file_path') or ''
file_ = file_path.replace('\\', '/')
rel = os.path.relpath(file_path, dir_).replace('\\', '/') if os.path.isabs(file_path) else file_

if ti.get('content') is not None:
    content = ti.get('content')
elif ti.get('new_string') is not None:
    content = ti.get('new_string')
elif isinstance(ti.get('edits'), list):
    content = '\n'.join(e.get('new_string', '') for e in ti['edits'])
else:
    content = ''

if re.match(r'^pipeline/approvals/', rel):
    block('agents may not modify pipeline/approvals/. Ask the human to type "approve HG-n".')

secret = find_secret(content, True)
if secret:
    block(f'content contains a secret ({secret}). Use environment variables / config placeholders instead.')

# PII in log statements (Java logger/System.out, TS console/logger) — flag lines that log PII-named values
LOG_LINE = re.compile(r'(log(ger)?\.(trace|debug|info|warn|error)|System\.(out|err)\.print|console\.(log|info|warn|error|debug))\s*\(', re.IGNORECASE)
PII_NAME = re.compile(r'(e-?mail|phone|msisdn|cardnumber|cardno|cvv|iban|\bssn\b|aadhaar|payment|customername)', re.IGNORECASE)
for line in content.split('\n'):
    if LOG_LINE.search(line) and PII_NAME.search(line):
        block(f'log statement appears to emit PII (email/phone/payment/customer identity): "{line.strip()[:120]}". Log ids, never PII.')

if re.match(r'^(backend|frontend)/src/', rel):
    feat = active_feature(dir_)
    if feat:
        g = gate_status(dir_, feat['feature'], 'HG-3')
        if g != 'APPROVED':
            block(f'feature {feat["feature"]} is active but gate HG-3 (plan approval) is {g}. Application code may not be edited until the human types "approve HG-3".')
sys.exit(0)
