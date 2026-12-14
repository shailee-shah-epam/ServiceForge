#!/usr/bin/env python3
# Claude Stop / Copilot agentStop hook. Starts the write worker detached and exits without blocking the turn.
import os
import sys
import json
import subprocess

if os.environ.get('SF_MEMORY_DISABLED', '').strip().lower() in ('1', 'true', 'yes', 'on'):
    sys.exit(0)   # memory disabled: don't start the write worker

raw = ''
try:
    raw = sys.stdin.read()
except Exception:
    pass
try:
    input_ = json.loads(raw or '{}')
except Exception:
    input_ = {}
if input_.get('stop_hook_active'):
    sys.exit(0)
try:
    here = os.path.dirname(os.path.abspath(__file__))
    args = [sys.executable, os.path.join(here, '..', 'write_path.py'), '--repo', '--quiet']
    if input_.get('transcript_path') and not os.environ.get('SF_MEMORY_REPO_ONLY'):
        args += ['--transcript', input_['transcript_path']]
    env = dict(os.environ)
    if os.environ.get('SF_MEMORY_REPO_ONLY'):
        env.pop('PROJECT_DIR', None)
    else:
        env['PROJECT_DIR'] = input_.get('cwd') or os.environ.get('PROJECT_DIR') or os.getcwd()
    kwargs = {}
    if os.name == 'nt':
        kwargs['creationflags'] = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        kwargs['start_new_session'] = True
    subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env, **kwargs)
except Exception:
    pass
sys.exit(0)