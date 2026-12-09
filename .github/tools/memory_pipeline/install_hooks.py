#!/usr/bin/env python3
# Idempotently merges the two memory hooks into .claude/settings.json (keeps every existing hook). Run: python memory/memory_pipeline/install_hooks.py
import os
import sys
import json

file = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', '.claude', 'settings.json')
s = {}
if os.path.exists(file):
    with open(file, 'r', encoding='utf8') as f:
        s = json.load(f)
s.setdefault('hooks', {})
want = {'Stop': '.github/tools/memory_pipeline/hooks/post_turn_hook.py', 'UserPromptSubmit': '.github/tools/memory_pipeline/hooks/jit_inject_hook.py'}
for ev, script in want.items():
    cmd = f'python "$CLAUDE_PROJECT_DIR/{script}"'
    s['hooks'].setdefault(ev, [])
    if script not in json.dumps(s['hooks'][ev]):
        s['hooks'][ev].append({'hooks': [{'type': 'command', 'command': cmd}]})
os.makedirs(os.path.dirname(file), exist_ok=True)
with open(file, 'w', encoding='utf8') as f:
    f.write(json.dumps(s, indent=2) + '\n')
print('memory hooks registered in .claude/settings.json')
