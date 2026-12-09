#!/usr/bin/env python3
"""UserPromptSubmit: (1) block prompts containing secrets or PII before they reach the LLM,
(2) record human approvals ("approve HG-3 <note>" / "reject HG-3 <reason>") deterministically."""
import os
import re
import sys
from datetime import datetime, timezone

from lib import read_input, project_dir, block, find_secret, find_pii, active_feature, approvals_file

input_ = read_input()
prompt = input_.get('prompt', '')
dir_ = project_dir(input_)

secret = find_secret(prompt)
if secret:
    block(f'prompt appears to contain a secret ({secret}). Remove it and rotate it if it was real.')
pii = find_pii(prompt)
if pii:
    block(f'prompt appears to contain PII ({pii}). Use synthetic data (e.g. jane@example.com) instead.')

m = re.match(r'^\s*(approve|reject)\s+(HG-[1-6])\b[:\s-]*(.*)$', prompt, re.IGNORECASE | re.MULTILINE)
if m:
    feat = active_feature(dir_)
    if not feat:
        sys.stdout.write('No active pipeline feature (pipeline/state/active-feature.json); approval not recorded.\n')
        sys.exit(0)
    decision = 'APPROVED' if m.group(1).lower() == 'approve' else 'REJECTED'
    file_ = approvals_file(dir_, feat['feature'])
    os.makedirs(os.path.dirname(file_), exist_ok=True)
    if not os.path.exists(file_):
        with open(file_, 'w', encoding='utf-8') as f:
            f.write(
                f"# Feature {feat['feature']} — Approval Log\n\n"
                "Written only by the prompt-guard hook from a human's typed message. Agents cannot edit this file.\n\n"
                "| Gate | Decision | Timestamp (UTC) | By | Note |\n|---|---|---|---|---|\n"
            )
    note = (m.group(3) or '').replace('|', '/').strip() or '-'
    gate = m.group(2).upper()
    ts = datetime.now(timezone.utc).isoformat()
    with open(file_, 'a', encoding='utf-8') as f:
        f.write(f'| {gate} | {decision} | {ts} | human (typed prompt) | {note} |\n')
    rel = os.path.relpath(file_, dir_)
    sys.stdout.write(
        f'ServiceForge: recorded {decision} for {gate} on feature {feat["feature"]} in {rel}. '
        'Continue the pipeline accordingly.\n'
    )
sys.exit(0)
