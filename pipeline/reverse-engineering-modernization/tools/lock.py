#!/usr/bin/env python3
"""python3 tools/lock.py FILE "locked immutable"   - the only way the orchestrator changes a document: set the Status header.
Used after a validator approval (regression baseline) or to flip draft->validated. Refuses to touch an already-locked file."""
import re, sys
from _common import *
f, val = pathlib.Path(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 else "locked")
f = resolve_arg(f)
t = read_text(f)
if re.search(r"(?im)^\W*status\W*:\W*locked", t) and not val.startswith("locked"): die(f"{f.name} is already locked; only a human-approved revision may change it")
if re.search(r"(?im)^\W*status\W*:.*$", t): t = re.sub(r"(?im)^(\W*)status(\W*):.*$", rf"\1Status\2: {val}", t, count=1)
else: t = f"Status: {val}\n\n" + t
f.write_text(t); print(f"{f.name}: Status: {val}")
