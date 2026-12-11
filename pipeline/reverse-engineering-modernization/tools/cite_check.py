#!/usr/bin/env python3
"""Mechanical citation verification. Every claim cites `path:Lstart-Lend` (or `path:Lnn`).
  cite_check.py DOC [--sample 0.3] [--min 10] [--show]
Checks each (sampled) citation: file exists, range inside the file. --show prints the cited lines so a validator can compare them
with the claim. A citation to a file that does not exist is INVENTED, regardless of score."""
import argparse, random, re
from _common import *
CITE = re.compile(r"`?([\w./\\\-]+\.\w{1,6}):L?(\d+)(?:\s*[-–]\s*L?(\d+))?`?")

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("doc"); ap.add_argument("--sample", type=float, default=1.0); ap.add_argument("--min", type=int, default=10)
    ap.add_argument("--show", action="store_true"); ap.add_argument("--seed", type=int, default=7); a = ap.parse_args()
    text = read_text(resolve_arg(a.doc)); root = legacy_root()
    cites = sorted({(m.group(1), int(m.group(2)), int(m.group(3) or m.group(2))) for m in CITE.finditer(text)})
    if not cites: print("NO CITATIONS FOUND in", a.doc); sys.exit(1)
    random.Random(a.seed).shuffle(cites); k = min(len(cites), max(a.min, int(len(cites) * a.sample))); picked = cites[:k]; bad = 0
    print(f"{len(cites)} distinct citations; verifying {k}")
    for f, s, e in picked:
        p = root / f
        if not p.is_file(): print(f"  INVENTED  {f}:{s}-{e}  (file does not exist)"); bad += 1; continue
        n = len(read_text(p).splitlines())
        if s < 1 or e < s or e > n: print(f"  INCORRECT {f}:{s}-{e}  (file has {n} lines)"); bad += 1; continue
        print(f"  ok        {f}:{s}-{e}")
        if a.show: [print(f"      {i:>5}| {l}") for i, l in enumerate(read_text(p).splitlines()[s - 1:e][:12], s)]
    print(f"RESULT: {bad} bad of {k} verified"); sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
