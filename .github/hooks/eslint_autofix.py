#!/usr/bin/env python3
"""PostToolUse(Write|Edit|MultiEdit): run `eslint --fix` on changed Angular files. Remaining errors are fed back.
No-op (with a one-line note) if ESLint is not installed yet — see pipeline/decisions/pipeline-decisions.md (D-P6)."""
import os
import re
import subprocess
import sys

from lib import read_input, project_dir

input_ = read_input()
if input_.get('tool_name') not in ('Write', 'Edit', 'MultiEdit'):
    sys.exit(0)
dir_ = project_dir(input_)
abs_ = os.path.abspath(os.path.join(dir_, (input_.get('tool_input') or {}).get('file_path') or ''))
fe = os.path.join(dir_, 'frontend')
if not abs_.startswith(os.path.join(fe, 'src')) or not re.search(r'\.(ts|html)$', abs_):
    sys.exit(0)

bin_ = os.path.join(fe, 'node_modules', '.bin', 'eslint.cmd' if sys.platform == 'win32' else 'eslint')
has_cfg = any(
    os.path.exists(os.path.join(fe, f))
    for f in ('eslint.config.js', 'eslint.config.mjs', '.eslintrc.json', '.eslintrc.js', '.eslintrc.cjs')
)
if not os.path.exists(bin_) or not has_cfg:
    sys.stdout.write('ESLint auto-fix skipped: ESLint not configured in frontend/ (run `ng add @angular-eslint/schematics`).\n')
    sys.exit(0)
r = subprocess.run([bin_, '--fix', abs_], cwd=fe, capture_output=True, text=True, shell=(sys.platform == 'win32'))
if r.returncode != 0:
    rel = os.path.relpath(abs_, dir_)
    sys.stderr.write(f'ESLint reported errors that --fix could not resolve in {rel}:\n{r.stdout or ""}{r.stderr or ""}\n')
    sys.exit(2)
sys.exit(0)
