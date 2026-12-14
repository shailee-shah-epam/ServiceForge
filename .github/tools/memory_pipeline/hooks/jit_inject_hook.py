#!/usr/bin/env python3
# JIT read path for Claude UserPromptSubmit and Copilot userPromptTransformed.
# FAIL-OPEN: any error, missing store, or empty result => print nothing, exit 0. It never blocks a prompt.
import os
import re
import sys
import json
import tempfile

if os.environ.get('SF_MEMORY_DISABLED', '').strip().lower() in ('1', 'true', 'yes', 'on'):
    sys.exit(0)   # memory disabled: inject nothing

try:
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, '..'))
    input_ = json.loads(sys.stdin.read() or '{}')
    prompt = (input_.get('prompt') or '').strip()
    if len(re.findall(r'\S+', prompt)) < 4 or re.match(r'^(approve|reject)\s+HG-\d', prompt, re.I):
        sys.exit(0)   # trivial prompt / gate command: skip
    import config as cfg
    from read_path import retrieve
    session_id = re.sub(r'[^\w-]', '', str(input_.get('sessionId') or input_.get('session_id') or 'nosession'))
    sf = os.path.join(tempfile.gettempdir(), f'sf-memory-{session_id}.json')
    sess = {'ids': [], 'tokens': 0}
    try:
        with open(sf, 'r', encoding='utf8') as f:
            sess = json.load(f)
    except Exception:
        pass
    remaining = cfg.SESSION_CEILING - sess['tokens']
    if remaining < 60:
        sys.exit(0)   # session ceiling reached
    r = retrieve(prompt=prompt, ceiling=min(cfg.TOKEN_CEILING, remaining), exclude=set(sess['ids']))
    if r['injection']:
        with open(sf, 'w', encoding='utf8') as f:
            json.dump({'ids': sess['ids'] + [i['id'] for i in r['items']], 'tokens': sess['tokens'] + r['tokens']}, f)
        if isinstance(input_.get('transformedPrompt'), str):
            sys.stdout.write(json.dumps({'modifiedTransformedPrompt': input_['transformedPrompt'] + '\n\n' + r['injection']}))
        else:
            sys.stdout.write(r['injection'] + '\n')
except Exception:
    pass   # fail open
sys.exit(0)