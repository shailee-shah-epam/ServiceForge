#!/usr/bin/env python3
"""PreToolUse(Bash): shipping gate. `git push` / `gh pr create` need HG-5 (risk decision) + HG-6 (ship) approved,
and a PR needs a Jira ticket ID (plugin-enforced: no PR without ticket ID)."""
import os
import re
import sys

from lib import read_input, project_dir, block, active_feature, gate_status

input_ = read_input()
if input_.get('tool_name') != 'Bash':
    sys.exit(0)
cmd = (input_.get('tool_input') or {}).get('command') or ''
is_push = re.search(r'\bgit\s+push\b', cmd) is not None
is_pr = re.search(r'\bgh\s+pr\s+create\b', cmd) is not None
if not is_push and not is_pr:
    sys.exit(0)

dir_ = project_dir(input_)
feat = active_feature(dir_)
if not feat:
    if is_pr:
        block('no active pipeline feature; PRs must be produced through the pipeline (Phase 10) so Jira linkage and approvals exist.')
    sys.exit(0)

for g in ('HG-5', 'HG-6'):
    s = gate_status(dir_, feat['feature'], g)
    if s != 'APPROVED':
        block(f'cannot ship feature {feat["feature"]}: gate {g} is {s}. The human must type "approve {g}".')

if is_pr:
    JIRA = re.compile(r'\b[A-Z][A-Z0-9]{1,9}-\d+\b')
    pr_file_content = ''
    pr_path = os.path.join(dir_, f'pipeline/pr/feature-{feat["feature"]}-pr.md')
    try:
        with open(pr_path, 'r', encoding='utf-8') as f:
            pr_file_content = f.read()
    except Exception:
        block(f'pipeline/pr/feature-{feat["feature"]}-pr.md not found. Run Phase 10 (pr-generator-agent) first.')
    jira = feat.get('jira') or ''
    if not jira or not JIRA.search(jira):
        block('no valid Jira ticket ID in pipeline/state/active-feature.json ("jira"). No PR without a ticket ID.')
    if not JIRA.search(cmd) and not re.search(r'--body-file|-F\s', cmd):
        block(f'PR title/body must reference {jira}.')
    if jira not in pr_file_content:
        block(f'PR description file does not reference {jira}.')
sys.exit(0)
