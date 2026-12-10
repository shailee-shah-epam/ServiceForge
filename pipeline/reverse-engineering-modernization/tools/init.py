#!/usr/bin/env python3
"""python3 pipeline/reverse-engineering-modernization/tools/init.py [--repo ../..] [--sources backend frontend]
Point the kit at the repository (source roots only), create the output folders and the status file."""
import argparse, subprocess
from _common import *

ap = argparse.ArgumentParser()
ap.add_argument("--repo", default="../..", help="repository root, relative to the kit folder")
ap.add_argument("--sources", nargs="+", default=["backend", "frontend"], help="folders (relative to the repo root) to analyse")
a = ap.parse_args()
repo = (KIT / a.repo).resolve()
missing = [s for s in a.sources if not (repo / s).is_dir()]
if missing:
    die(f"source folder(s) not found under {repo}: {missing}")
c = cfg(); c["repo_root"] = a.repo; c["source_roots"] = a.sources
CONFIG.write_text(json.dumps(c, indent=1)); cfg(reload=True)
for base, subs in ((E1, ["raw", "scan", "analyse/domain-model/bounded-contexts", "specify", "document/architecture", "reviews", "gates"]),
                   (E2, ["guardrails", "raw", "gates", "reviews", "lld-specs", "behavioral-test-scenarios"]),
                   (E3, ["gates", "reviews", "reports", "raw"])):
    for s in subs:
        (base / s).mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, str(KIT / "tools/status.py"), "log", "--phase", "init", "--step", "init", "--event", "DONE",
                "--note", f"repo_root={a.repo} sources={'+'.join(a.sources)}"])
print(f"initialised. repo_root={repo}  source_roots={[str(p.relative_to(repo)) for p in source_roots()]}")
print("Next: follow pipeline/reverse-engineering-modernization/reverse-engineering-orchestration.md")