#!/usr/bin/env python3
"""Run: python .github/hooks/selftest.py — exercises every guardrail against a temp project dir."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
tmp = tempfile.mkdtemp(prefix='sf-hooks-')
os.makedirs(os.path.join(tmp, 'pipeline/state'), exist_ok=True)
os.makedirs(os.path.join(tmp, 'pipeline/pr'), exist_ok=True)

fail = 0


def run(hook, input_):
    env = {**os.environ, 'CLAUDE_PROJECT_DIR': tmp}
    return subprocess.run(
        [sys.executable, os.path.join(HERE, hook)],
        input=json.dumps(input_), capture_output=True, text=True, env=env,
    )


def t(name, hook, input_, expect_code):
    global fail
    r = run(hook, input_)
    ok = r.returncode == expect_code
    if not ok:
        fail += 1
    print(f'{"PASS" if ok else "FAIL"}  {name} (exit {r.returncode}, want {expect_code})' + ('' if ok else '\n   ' + (r.stderr or r.stdout)))
    return r


def bash(c):
    return {'tool_name': 'Bash', 'tool_input': {'command': c}}


def write(f, c):
    return {'tool_name': 'Write', 'tool_input': {'file_path': os.path.join(tmp, f), 'content': c}}


def set_feature(o):
    with open(os.path.join(tmp, 'pipeline/state/active-feature.json'), 'w', encoding='utf-8') as f:
        json.dump(o, f)


def approvals(p):
    os.makedirs(os.path.join(tmp, 'pipeline/approvals'), exist_ok=True)
    with open(os.path.join(tmp, 'pipeline/approvals/feature-2-approvals.md'), 'w', encoding='utf-8') as f:
        f.write(p)


# prompt-guard
t('prompt: clean', 'prompt_guard.py', {'prompt': 'develop this feature: parts reservation'}, 0)
t('prompt: AWS key blocked', 'prompt_guard.py', {'prompt': 'use AKIAIOSFODNN7EXAMPLE for s3'}, 2)
t('prompt: JWT blocked', 'prompt_guard.py', {'prompt': 'token eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U'}, 2)
t('prompt: real email blocked', 'prompt_guard.py', {'prompt': 'contact john.smith@gmail.com'}, 2)
t('prompt: example.com email allowed', 'prompt_guard.py', {'prompt': 'contact jane@example.com'}, 0)
t('prompt: card (Luhn) blocked', 'prompt_guard.py', {'prompt': 'card 4111 1111 1111 1111'}, 2)
t('prompt: phone blocked', 'prompt_guard.py', {'prompt': 'call +91 98765 43210'}, 2)
# approvals recorded from typed prompt
set_feature({'feature': 2, 'slug': 'parts', 'jira': 'SF-123'})
r = t('prompt: approve HG-3 recorded', 'prompt_guard.py', {'prompt': 'approve HG-3 plan looks good'}, 0)
print('   ->', r.stdout.strip())

# destructive-guard
t('bash: ls ok', 'destructive_guard.py', bash('ls -la'), 0)
t('bash: rm -rf blocked', 'destructive_guard.py', bash('rm -rf backend/target'), 2)
t('bash: force push blocked', 'destructive_guard.py', bash('git push --force origin feature/x'), 2)
t('bash: push main blocked', 'destructive_guard.py', bash('git push origin main'), 2)
t('bash: reset --hard blocked', 'destructive_guard.py', bash('git reset --hard HEAD~1'), 2)
t('bash: DROP TABLE blocked', 'destructive_guard.py', bash('psql -c "DROP TABLE jobs"'), 2)
t('bash: approvals tamper blocked', 'destructive_guard.py', bash('echo "| HG-3 | APPROVED |" >> pipeline/approvals/feature-2-approvals.md'), 2)
t('bash: approvals read ok', 'destructive_guard.py', bash('cat pipeline/approvals/feature-2-approvals.md'), 0)

# write-guard
t('write: AWS key blocked', 'write_guard.py', write('pipeline/x.md', 'key=AKIAIOSFODNN7EXAMPLE'), 2)
t('write: hardcoded password blocked', 'write_guard.py', write('pipeline/x.md', 'password = "hunter2hunter2"'), 2)
t('write: PII log blocked', 'write_guard.py', write('pipeline/x.java', 'log.info("booked for " + customer.getEmail());'), 2)
t('write: id log ok', 'write_guard.py', write('pipeline/x.java', 'log.info("booked job {}", job.getId());'), 0)
t('write: approvals blocked', 'write_guard.py', write('pipeline/approvals/feature-2-approvals.md', 'x'), 2)
t('write: src with HG-3 approved ok', 'write_guard.py', write('backend/src/main/java/A.java', 'class A{}'), 0)
approvals('| Gate | Decision |\n|---|---|\n')
t('write: src without HG-3 blocked', 'write_guard.py', write('backend/src/main/java/A.java', 'class A{}'), 2)
approvals('| HG-3 | APPROVED | t | human | - |\n| HG-3 | REJECTED | t | human | redo |\n')
t('write: src after HG-3 rejected blocked', 'write_guard.py', write('backend/src/main/java/A.java', 'class A{}'), 2)
os.remove(os.path.join(tmp, 'pipeline/state/active-feature.json'))
t('write: src with no active feature ok (bugfix flow)', 'write_guard.py', write('backend/src/main/java/A.java', 'class A{}'), 0)

# ship-guard
set_feature({'feature': 2, 'slug': 'parts', 'jira': 'SF-123'})
approvals('| HG-5 | APPROVED | t | h | - |\n')
t('ship: push without HG-6 blocked', 'ship_guard.py', bash('git push -u origin feature/SF-123-parts'), 2)
approvals('| HG-5 | APPROVED | t | h | - |\n| HG-6 | APPROVED | t | h | - |\n')
t('ship: push with HG-5+6 ok', 'ship_guard.py', bash('git push -u origin feature/SF-123-parts'), 0)
t('ship: PR without pr file blocked', 'ship_guard.py', bash('gh pr create --title "[SF-123] x" --body-file pipeline/pr/feature-2-pr.md'), 2)
with open(os.path.join(tmp, 'pipeline/pr/feature-2-pr.md'), 'w', encoding='utf-8') as f:
    f.write('# [SF-123] Parts reservation')
t('ship: PR with Jira ok', 'ship_guard.py', bash('gh pr create --title "[SF-123] x" --body-file pipeline/pr/feature-2-pr.md'), 0)
set_feature({'feature': 2, 'slug': 'parts', 'jira': ''})
t('ship: PR without Jira blocked', 'ship_guard.py', bash('gh pr create --title "x" --body-file pipeline/pr/feature-2-pr.md'), 2)

# eslint-autofix (no eslint configured -> graceful no-op)
t('eslint: not configured is a no-op', 'eslint_autofix.py', {'tool_name': 'Edit', 'tool_input': {'file_path': os.path.join(tmp, 'frontend/src/app/a.ts')}}, 0)

shutil.rmtree(tmp, ignore_errors=True)
print(f'\n{fail} FAILED' if fail else '\nAll guardrail tests passed')
sys.exit(1 if fail else 0)
