#!/usr/bin/env python3
"""Step 0 for modernization-planner. Scores every module on the four MECHANICAL dimensions (1-5):
coupling (code graph), test coverage today, behavioural-complexity PROXY, compliance sensitivity.
framework_gap and nfr_criticality are deliberately left null - the planner fills them from the target architecture."""
import collections, re
from _common import *

BRANCH = re.compile(r"\b(if|else\s+if|elif|for|foreach|while|case|catch|switch)\b|&&|\|\|")
NORM = lambda s: re.sub(r"(tests?|spec|it)$|^(tests?)_?|[_.\-]", "", s.lower())

def bucket(vals):
    n = len(vals); out = {}
    if len(set(vals.values())) <= 1: return {k: 1 for k in vals}
    arr = sorted(vals.values())
    for k, v in vals.items():
        r = (sum(x < v for x in arr) + 0.5 * sum(x == v for x in arr)) / n
        out[k] = 1 + min(4, int(r * 5))
    return out

def exclusions(md_path):
    """Parse dead-code-exclusion.md rows: | Level | Target | Decision | Reason | Evidence |  (Level = module|file|symbol).
    Only rows whose Decision starts with EXCLUDE count; FALSE-POSITIVE rows are published but stay in scope."""
    mods, files = set(), set()
    for ln in read_text(md_path).splitlines():
        c = [x.strip().strip("`") for x in ln.strip().strip("|").split("|")]
        if len(c) >= 3 and c[0].lower() in ("module", "file", "symbol") and c[2].upper().startswith("EXCLUDE"):
            t = c[1].split("::")[0].rstrip("/")
            if c[0].lower() == "module": mods.add(t)
            elif c[0].lower() == "file": files.add(t)
    return mods, files

def paths_in(md_path):
    return set(re.findall(r"[\w./\-]+\.\w{1,5}", read_text(md_path))) if md_path.exists() else set()

def main():
    inv = json.loads((E1 / "raw/inventory.json").read_text()); g = json.loads((E1 / "raw/graph.json").read_text())
    comp = E1 / "scan/compliance-map.md"
    if not comp.exists(): die(E1 / "scan/compliance-map.md missing - compliance sensitivity cannot be derived (prereq gate should have caught this)")
    ex_mods, ex_files = exclusions(E1 / "analyse/dead-code-exclusion.md"); comp_paths = paths_in(comp)
    mods = collections.defaultdict(lambda: {"src": [], "tests": []})
    for f in inv["files"]:
        m = str(pathlib.PurePosixPath(f["path"]).parent)
        if f["kind"] == "source": mods[m]["src"].append(f)
        elif f["kind"] == "test": mods[m]["tests"].append(f)
    mods = {m: v for m, v in mods.items() if v["src"]}
    test_stems = set()
    for f in inv["files"]:
        if f["kind"] == "test": test_stems.add(NORM(pathlib.PurePosixPath(f["path"]).stem))
    N = {n["id"]: n for n in g["nodes"]}; fan = collections.Counter()
    for e in g["edges"]:
        a, b = N[e["from"]], N[e["to"]]
        if a["test"] or b["test"] or a["module"] == b["module"]: continue
        fan[a["module"]] += 1; fan[b["module"]] += 1
    rows, cx, cp = {}, {}, {}
    for m, v in mods.items():
        lines = sum(f["lines"] for f in v["src"]); br = 0
        for f in v["src"]: br += len(BRANCH.findall(read_text(legacy_root() / f["path"])))
        dens = br / max(lines, 1) * 100
        tested = sum(NORM(pathlib.PurePosixPath(f["path"]).stem) in test_stems for f in v["src"])
        gap = 1 - tested / len(v["src"])
        rows[m] = {"module": m, "files": len(v["src"]), "lines": lines, "branch_density": round(dens, 1), "files_with_tests": tested, "test_gap": round(gap, 2),
                   "excluded_by_deadcode": m in ex_mods or all(f["path"] in ex_files for f in v["src"]),
                   "compliance_files": [f["path"] for f in v["src"] if f["path"] in comp_paths], "fan": fan[m]}
        cx[m] = lines / 1000 + dens / 10
    coup, cplx = bucket({m: r["fan"] for m, r in rows.items()}), bucket(cx)
    for m, r in rows.items():
        r["coupling"] = coup[m]; r["complexity_proxy"] = cplx[m]
        r["test_coverage_gap"] = 1 + min(4, int(r["test_gap"] * 5)) if r["test_gap"] < 1 else 5
        r["compliance"] = 5 if r["compliance_files"] else 1
        r["framework_gap"] = None; r["nfr_criticality"] = None
    out_path("e2", "raw", "routing-scores.json").write_text(json.dumps({"graph_tier": g["tier"], "modules": list(rows.values())}, indent=1))
    L = ["# Routing Scores (RAW — script output, tool: routing_score.py)", "", f"Graph tier: **{g['tier']}**. Percentile buckets are relative WITHIN this run.",
         "`complexity_proxy` is a proxy from lines + branch density: the planner must confirm or override it and say which. `framework_gap` and `nfr_criticality` are NOT derivable here.", "",
         "| Module | Files | Lines | Coupling | Test gap | Complexity (proxy) | Compliance | Framework gap | NFR crit. | On exclusion list |", "|---|---:|---:|---:|---:|---:|---:|---|---|---|"]
    L += [f"| `{r['module']}` | {r['files']} | {r['lines']} | {r['coupling']} | {r['test_coverage_gap']} | {r['complexity_proxy']} | {r['compliance']} | _planner_ | _planner_ | {'yes' if r['excluded_by_deadcode'] else 'no'} |" for r in rows.values()]
    out_path("e2", "raw", "routing-scores-raw.md").write_text("\n".join(L) + "\n")
    print(f"routing_score: {len(rows)} modules -> e2/raw/routing-scores.json")

if __name__ == "__main__":
    main()
