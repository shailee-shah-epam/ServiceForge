#!/usr/bin/env python3
"""Deterministic dead-code candidates: reachability from non-test entry points over graph.json,
then the four false-positive checks. Output is CANDIDATES - the dead-code-analyzer agent verifies each.
Nothing is ever deleted from the legacy tree."""
import collections, re
from _common import *

DYN = re.compile(r"getattr\(|importlib|__import__|Class\.forName|\.getMethod\(|Activator\.CreateInstance|Type\.GetType|reflect\.|eval\(|require\(\s*[^'\"]|\[\s*['\"]\w+['\"]\s*\]\s*\(")
DEPR = re.compile(r"@Deprecated|\[Obsolete|deprecated|\bDEPRECATED\b|superseded|@deprecated", re.I)

def main():
    g = json.loads((E1 / "raw" / "graph.json").read_text()); N = {n["id"]: n for n in g["nodes"]}
    adj, tadj = collections.defaultdict(set), collections.defaultdict(set)
    for e in g["edges"]: adj[e["from"]].add(e["to"])
    def reach(seeds):
        seen, q = set(seeds), collections.deque(seeds)
        while q:
            x = q.popleft()
            for y in adj[x]:
                if y not in seen: seen.add(y); q.append(y)
        return seen
    live = reach([n["id"] for n in N.values() if n["entry"] and not n["test"]])
    tlive = reach([n["id"] for n in N.values() if n["test"]])
    root = legacy_root(); cache = {}
    def text(f): 
        if f not in cache: cache[f] = read_text(root / f)
        return cache[f]
    cfg_text = "\n".join(read_text(p) for p in walk_source(root) if p.suffix.lower() in (".xml", ".yml", ".yaml", ".json", ".properties", ".config", ".toml", ".ini",".html"))
    name_count = collections.Counter(n["name"] for n in N.values() if n["kind"] == "function")
    ambiguous_targets = {e["to"] for e in g["unresolved_dispatch"]}
    cands = []
    for n in N.values():
        if n["kind"] != "function" or n["test"] or n["id"] in live: continue
        lines = text(n["file"]).splitlines(); body = "\n".join(lines[max(0, n["line_start"] - 4):n["line_end"]])
        cls = "test-only" if n["id"] in tlive else "deprecated" if DEPR.search(body) else "unreachable"
        fp = []
        if DYN.search(text(n["file"])) or n["id"] in ambiguous_targets or name_count[n["name"]] > 1: fp.append("1-dynamic-dispatch")
        if re.search(rf"\b{re.escape(n['name'])}\b", cfg_text): fp.append("2-config-driven")
        if n["id"] in tlive: fp.append("3-test-only")
        if not any(m["to"] == n["module"] for m in g["module_edges"]) and re.search(r"\b(public|export)\b", lines[n["line_start"] - 1] if n["line_start"] <= len(lines) else ""):
            fp.append("4-externally-callable")
        cands.append({"id": n["id"], "file": n["file"], "lines": f"{n['line_start']}-{n['line_end']}", "class": cls, "fp_checks_tripped": fp,
                      "verdict": "false-positive-risk" if fp else "likely-dead"})
    out_path("e1", "raw", "dead-code-candidates.json").write_text(json.dumps({"tier": g["tier"], "reachable": len(live), "total": len(N), "candidates": cands}, indent=1))
    L = ["# Dead-Code Candidates (RAW — script output, tool: deadcode.py)", "", f"Graph tier: **{g['tier']}**. Reachable nodes: {len(live)} / {len(N)}.",
         "These are CANDIDATES. An unverified candidate is a risk, not a finding. Four FP checks: 1 dynamic dispatch · 2 config-driven · 3 test-only · 4 externally callable.", "",
         "| Node | File:Lines | Class | FP checks tripped | Verdict |", "|---|---|---|---|---|"]
    L += [f"| `{c['id']}` | `{c['file']}:{c['lines']}` | {c['class']} | {', '.join(c['fp_checks_tripped']) or '—'} | {c['verdict']} |" for c in cands]
    out_path("e1", "raw", "dead-code-candidates-raw.md").write_text("\n".join(L) + "\n")
    print(f"deadcode: {len(cands)} candidates ({sum(c['verdict']=='likely-dead' for c in cands)} likely-dead, {sum(c['verdict']!='likely-dead' for c in cands)} false-positive-risk)")

if __name__ == "__main__":
    main()
