#!/usr/bin/env python3
"""Score gate + human gate records.
  evaluate REPORT --profile e1|e2 --phase early|late [--history 91,92,92] [--iteration N]
  pending --gate NAME --summary FILE        (agents/orchestrator: writes Status: PENDING)
  approve --gate NAME --by "Full Name"      (HUMAN ONLY - blocked for agents by hooks/guard.py)
The orchestrator RE-PARSES every dimension itself and recomputes the weighted score; it never trusts the validator's headline."""
import argparse, datetime, re
from _common import *

PROFILES = {
 "e1": {"weights": {"source_accuracy": .35, "format": .25, "completeness": .25, "diagram": .15}, "pass": 95, "min_dim": 90, "revision_band": 5, "cap": {"early": 10, "late": 6}},
 "e2": {"weights": {"requirement_coverage": .30, "constraint_realism": .25, "internal_consistency": .20, "traceability": .15, "clarity": .10}, "pass": 85, "min_dim": 0, "revision_band": 5, "cap": {"early": 5, "late": 5}},
 "e3": {"weights": {"behavioural_parity": .35, "build_test_pass": .25, "ac_traceability": .20, "architecture_conformance": .20}, "pass": 90, "min_dim": 80, "revision_band": 5, "cap": {"early": 5, "late": 5}},
}

def parse(report):
    t = read_text(resolve_arg(report)); m = re.search(r"<<RETURN>>(.*?)<<END>>", t, re.S)
    if not m: return None
    kv = dict(re.findall(r"^\s*(\w+)\s*=\s*(.+?)\s*$", m.group(1), re.M))
    def pairs(s): return {a.strip(): b.strip() for a, b in (x.split(":", 1) for x in s.split(",") if ":" in x)}
    return {"status": kv.get("status", "OK"), "score": float(kv["score"]) if "score" in kv else None, "dims": pairs(kv.get("dimensions", "")),
            "critical": {k: int(v) for k, v in pairs(kv.get("critical", "")).items()}, "findings": {k: int(v) for k, v in pairs(kv.get("findings", "")).items()}}

def evaluate(a):
    P = PROFILES[a.profile]; r = parse(a.report); hist = [float(x) for x in a.history.split(",") if x] if a.history else []
    res = {"decision": None, "reasons": [], "warnings": []}
    if not r or r["status"] == "FAILED" or r["score"] is None:
        res.update(decision="FAILED", reasons=["no <<RETURN>> block, or status=FAILED: the agent narrated instead of writing, or the validator made no report. Re-dispatch."]); return res
    dims = {k: float(v) for k, v in r["dims"].items() if v.upper() not in ("NA", "N/A")}
    w = {k: P["weights"][k] for k in dims if k in P["weights"]}
    missing = [k for k in P["weights"] if k not in dims and k != "diagram"]
    if missing: res["warnings"].append(f"dimensions missing from report: {missing}")
    if not w: res.update(decision="FAILED", reasons=["no recognisable dimension scores"]); return res
    score = sum(dims[k] * w[k] for k in w) / sum(w.values()); res["recomputed_score"] = round(score, 1); res["reported_score"] = r["score"]
    if abs(score - r["score"]) > 2: res["warnings"].append(f"reported {r['score']} disagrees with recomputed {score:.1f}; using recomputed")
    crit = {k: v for k, v in r["critical"].items() if v > 0 and k in ("invented", "incorrect", "missing", "hard_fail")}
    iteration = a.iteration or (len(hist) + 1); cap = P["cap"][a.phase]
    below = [k for k, v in dims.items() if v < P["min_dim"]]
    if crit: res.update(decision="REJECTED", reasons=[f"auto-reject at any score: {crit}"])
    elif score >= P["pass"] and not below: res.update(decision="APPROVED", reasons=[f"score {score:.1f} >= {P['pass']}" + (f", every dimension >= {P['min_dim']}" if P["min_dim"] else ", zero hard-fails")])
    elif score >= P["pass"] - P["revision_band"] and not below: res.update(decision="REVISION", reasons=[f"score {score:.1f} within {P['revision_band']} points below the gate"])
    else: res.update(decision="REJECTED", reasons=[f"score {score:.1f} < gate {P['pass']}" + (f"; dimensions under {P['min_dim']}: {below}" if below else "")])
    series = hist + [score]
    if res["decision"] != "APPROVED":
        if len(series) >= 4 and all(series[-j] - series[-j - 1] <= 1 for j in (1, 2, 3)):
            res.update(decision="ESCALATE"); res["reasons"].append("three stagnant or degrading rounds (<=1 point gain each): escalate now, do not burn the cap")
        elif iteration >= cap: res.update(decision="ESCALATE"); res["reasons"].append(f"iteration cap {cap} reached: escalate to the human, mark best-effort, attach findings")
    if res["decision"] == "APPROVED" and iteration == 1 and sum(r["findings"].values()) == 0:
        res["warnings"].append("approved on iteration 1 with zero findings: investigate whether the gate is broken (invented figures? rubber-stamping?) before accepting")
    res["iteration"] = iteration; res["cap"] = cap; return res

def gate_file(name):
    base = E3 if name.startswith("gate-d") else E2 if name.startswith("gate-c") else E1
    return base / "gates" / f"{name}.md"

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    e = sp.add_parser("evaluate"); e.add_argument("report"); e.add_argument("--profile", default="e1"); e.add_argument("--phase", default="early"); e.add_argument("--history", default=""); e.add_argument("--iteration", type=int, default=0)
    p = sp.add_parser("pending"); p.add_argument("--gate", required=True); p.add_argument("--summary", required=True)
    h = sp.add_parser("approve"); h.add_argument("--gate", required=True); h.add_argument("--by", required=True)
    a = ap.parse_args()
    if a.cmd == "evaluate": print(json.dumps(evaluate(a), indent=1))
    elif a.cmd == "pending":
        f = gate_file(a.gate); f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(f"# Gate record: {a.gate}\n\nStatus: PENDING\nApproved-by: \nApproved-at: \n\n## Summary presented to the human\n\n{read_text(resolve_arg(a.summary))}\n")
        print(f"{f} written as PENDING. Only a human may run: python3 tools/gate.py approve --gate {a.gate} --by \"<name>\"")
    elif a.cmd == "approve":
        f = gate_file(a.gate)
        if not f.exists() or "Status: PENDING" not in read_text(f): die(f"{a.gate} is not PENDING")
        t = read_text(f).replace("Status: PENDING", "Status: APPROVED").replace("Approved-by: \n", f"Approved-by: {a.by}\n").replace("Approved-at: \n", f"Approved-at: {datetime.datetime.now().isoformat(timespec='seconds')}\n")
        f.write_text(t); print(f"{a.gate} APPROVED by {a.by}")

if __name__ == "__main__":
    main()
