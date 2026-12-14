#!/usr/bin/env python3
"""Mechanical checks the orchestrator runs itself (no validator, no score).
  scan | prereq | routing | traceability | coverage | nfr | lld | all-e2
Exit 1 on blocking failures. `coverage` is non-blocking by design: it LISTS every uncovered criterion."""
import re, sys
from _common import *
AC = re.compile(r"\b(?:TGT-)?FEAT-\d{3}\.AC-\d{2}\b"); FEAT = re.compile(r"\bFEAT-\d{3}\b")
MODES = ["automated transform", "rewrite with compliance review", "rewrite", "strangler", "lift-and-shift", "exclude", "defer"]
BLANK = {"", "-", "—", "–", "tbd", "n/a", "na", "?", "_planner_", "todo"}

def table(path, must):
    rows, hdr = [], None
    for ln in read_text(path).splitlines():
        if not ln.strip().startswith("|"): hdr = None if rows else hdr; continue
        c = [x.strip().strip("`") for x in ln.strip().strip("|").split("|")]
        if hdr is None:
            if any(must in x.lower() for x in c): hdr = [x.lower() for x in c]
        elif not set("".join(c)) <= set("-: "): rows.append(dict(zip(hdr, c)))
    return rows
def col(row, *keys):
    for k in row:
        if any(x in k for x in keys): return row[k]
    return None
def slug(m): return m.replace("/", "__")
def status(path, word): return bool(re.search(rf"(?im)^\W*status\W*:\W*{word}", read_text(path)))
fails, warns = [], []
def need(ok, msg): (None if ok else fails.append(msg))

def scan():
    for f in ("source-inventory.md", "technology-context.md", "dependency-map.md", "cve-sast-secrets-report.md", "nfr-baseline.md", "compliance-map.md"):
        p = E1 / "scan" / f; need(p.exists() and p.stat().st_size > 50, f"scan/{f} missing or empty")
    need(status(E1 / "scan/nfr-baseline.md", "locked"), "nfr-baseline.md must carry 'Status: locked'")
    need(status(E1 / "scan/compliance-map.md", "locked"), "compliance-map.md must carry 'Status: locked'")

def prereq():
    fr = E1 / "specify/functional-requirements.md"
    need(fr.exists() and AC.search(read_text(fr)) is not None, "E1 Specify: functional-requirements.md missing or has no acceptance-criteria ids")
    need("source" in read_text(fr).lower(), "functional-requirements.md has no source references")
    scan()
    cg = E1 / "analyse/code-graph.md"; need(cg.exists() and re.search(r"(?i)evidence tier", read_text(cg)) is not None, "code-graph.md missing or does not declare its evidence tier")
    need((E1 / "analyse/dead-code-exclusion.md").exists(), "dead-code-exclusion.md missing")
    need(status(E1 / "document/regression-baseline.md", "locked immutable"), "regression-baseline.md must carry 'Status: locked immutable'")
    for g in ("gate-a-architecture", "gate-b-scope-baseline"):
        t = read_text(E1 / "gates" / f"{g}.md")
        need("Status: APPROVED" in t and re.search(r"Approved-by:\s*\S+", t) is not None, f"{g}: no human sign-off (Status: APPROVED + Approved-by). Present is not enough.")

def routing():
    sc = json.loads(read_text(E2 / "raw/routing-scores.json") or "{}").get("modules", [])
    rows = table(E2 / "complexity-routing-table.md", "module"); seen = {}
    for r in rows: seen.setdefault(col(r, "module"), []).append(r)
    need(bool(sc), "raw/routing-scores.json missing: run tools/routing_score.py"); need(bool(rows), "complexity-routing-table.md has no table")
    for m in sc:
        k = m["module"]; n = len(seen.get(k, []))
        need(n == 1, f"module `{k}` appears {n} times in routing table (must be exactly once)")
    for k in seen: need(any(m["module"] == k for m in sc), f"routing table has unknown module `{k}`")
    for k, rs in seen.items():
        r = rs[0]
        for d in ("coupling", "coverage", "complexity", "compliance", "framework", "nfr"):
            v = col(r, d); need(v is not None and v.lower() not in BLANK and re.fullmatch(r"[1-5]", v.split()[0] if v else "") is not None, f"`{k}`: dimension '{d}' blank or not 1-5 ({v!r}) - an incomplete row must not be published")
        mode = (col(r, "mode") or "").lower(); need(any(x in mode for x in MODES), f"`{k}`: mode {mode!r} is not one of the six modes")
        need((col(r, "reason") or "").lower() not in BLANK and len(col(r, "reason") or "") > 15, f"`{k}`: reasoning missing - the decision must be auditable")
        ex = next((m for m in sc if m["module"] == k), {}).get("excluded_by_deadcode")
        if ex: need("exclude" in mode, f"`{k}` is on the dead-code exclusion list: mode must be Exclude, found {mode!r}")
        comp = next((m for m in sc if m["module"] == k), {}).get("compliance")
        if comp == 5 and not ex: need("compliance review" in mode, f"`{k}` has compliance sensitivity 5: mode must be 'rewrite with compliance review'")

def traceability():
    feats = sorted(set(FEAT.findall(read_text(E1 / "specify/functional-requirements.md"))))
    rt = read_text(E2 / "complexity-routing-table.md"); need(bool(feats), "no FEAT ids in E1 catalog")
    for f in feats: need(f in rt, f"{f}: feature maps to no routed module (Features column) - untraceable scope")
    for t in table(E2 / "task-backlog.md", "epic"):
        i = col(t, "id", "task") or "?"
        need((col(t, "accept") or "").lower() not in BLANK, f"task {i}: no acceptance criterion"); need((col(t, "evidence") or "").lower() not in BLANK, f"task {i}: estimate with no evidence link")
    e1ac = set(AC.findall(read_text(E1 / "specify/functional-requirements.md"))); e1ac = {a for a in e1ac if not a.startswith("TGT-")}
    for a in sorted(set(AC.findall(read_text(E2 / "feature-stories.md")))):
        if not a.startswith("TGT-"): need(a in e1ac, f"story cites AC id {a} which exists in no E1 document (fabricated: fix, do not explain)")

def coverage():
    e1ac = {a for a in AC.findall(read_text(E1 / "specify/functional-requirements.md")) if not a.startswith("TGT-")}
    files = sorted((E2 / "behavioral-test-scenarios").glob("*.md")); cov = set()
    for f in files: cov |= set(AC.findall(read_text(f)))
    if len(files) < 2: warns.append("only %d scenario file(s): one file per capability - a single combined file breaks this check" % len(files))
    unc = sorted(e1ac - cov); pct = 100 * (1 - len(unc) / len(e1ac)) if e1ac else 0.0
    print(f"AC coverage: {pct:.1f}% ({len(e1ac) - len(unc)}/{len(e1ac)}) - NON-BLOCKING; every uncovered id must be listed in the summary:"); [print("  uncovered:", a) for a in unc]

def nfr():
    base = read_text(E1 / "scan/nfr-baseline.md"); tgt = read_text(E2 / "target-architecture.md"); sec6 = re.split(r"(?m)^#+\s*(?:§|Section\s*)?6\b", tgt)
    s6 = sec6[1] if len(sec6) > 1 else tgt
    for n in sorted(set(re.findall(r"\bNFR-\d{3}\b", base))):
        need(n in s6, f"{n}: baseline NFR absent from target §6")
        bl = next((l for l in base.splitlines() if n in l), ""); tl = [l for l in s6.splitlines() if n in l]
        if "NEEDS-EVIDENCE" in bl: 
            need(any("NEEDS-EVIDENCE" in l for l in tl), f"{n}: NEEDS-EVIDENCE marker dropped in §6")
            need(not any(re.search(r"\b\d+(\.\d+)?\s*(ms|s|sec|%|rps|req/s|tps|GB|MB)\b", l) for l in tl), f"{n}: concrete number written where baseline said NEEDS-EVIDENCE (fabrication risk)")
    for p in sorted(set(re.findall(r"\bPII-\d{3}\b", read_text(E1 / "scan/compliance-map.md")))): need(p in tgt, f"{p}: PII flow has no isolation design in target-architecture.md §7")

def lld():
    for r in table(E2 / "complexity-routing-table.md", "module"):
        m, mode = col(r, "module"), (col(r, "mode") or "").lower()
        if "exclude" in mode or "defer" in mode: continue
        need((E2 / "lld-specs" / f"{slug(m)}.md").exists(), f"lld-specs/{slug(m)}.md missing (one per routed module)")

CMDS = {"scan": scan, "prereq": prereq, "routing": routing, "traceability": traceability, "coverage": coverage, "nfr": nfr, "lld": lld}
if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else ""
    todo = ["routing", "traceability", "lld"] if c == "all-e2" else [c]
    if todo[0] not in CMDS: die(f"usage: check.py {'|'.join(CMDS)}|all-e2")
    for t in todo: CMDS[t]()
    [print("WARN:", w) for w in warns]; [print("FAIL:", f) for f in fails]
    print(f"{'PASS' if not fails else 'FAIL'}: {sys.argv[1]} ({len(fails)} blocking, {len(warns)} warnings)"); sys.exit(1 if fails else 0)
