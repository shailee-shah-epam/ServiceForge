#!/usr/bin/env python3
"""The status file is the ONLY state. Machine-parseable, appended after every step.
  log --phase P --step S --event E [--iter N] [--score X] [--note T]
  resume   -> first incomplete step (also run at SessionStart)      show -> the table      history --step S -> score history"""
import argparse, datetime, re
from _common import *
F = KIT / "status.md"; HEAD = "# Pipeline Status (append-only; machine-parseable)\n\n| ts | phase | step | iter | event | score | note |\n|---|---|---|---|---|---|---|\n"
EVENTS = {"START", "ITERATION", "DONE", "ESCALATE", "HUMAN_PENDING", "HUMAN_APPROVED", "FAILED", "GAP_LOGGED"}

def rows():
    out = []
    for ln in read_text(F).splitlines():
        c = [x.strip() for x in ln.strip().strip("|").split("|")]
        if len(c) == 7 and c[0] not in ("ts", "---") and re.match(r"\d{4}-", c[0]): out.append(dict(zip(["ts", "phase", "step", "iter", "event", "score", "note"], c)))
    return out

def steps(): return json.loads((KIT / "pipeline.json").read_text())["steps"]

def main():
    ap = argparse.ArgumentParser(); sp = ap.add_subparsers(dest="cmd", required=True)
    l = sp.add_parser("log"); [l.add_argument(f"--{k}", default="") for k in ("phase", "step", "event", "iter", "score", "note")]
    sp.add_parser("resume"); sp.add_parser("show"); h = sp.add_parser("history"); h.add_argument("--step", required=True)
    a = ap.parse_args()
    if a.cmd == "log":
        if a.event not in EVENTS: die(f"event must be one of {sorted(EVENTS)}")
        if not F.exists(): F.write_text(HEAD)
        with open(F, "a") as fh: fh.write(f"| {datetime.datetime.now().isoformat(timespec='seconds')} | {a.phase} | {a.step} | {a.iter} | {a.event} | {a.score} | {a.note.replace('|','/')} |\n")
    elif a.cmd == "show": print(read_text(F) or "(no status yet)")
    elif a.cmd == "history":
        print(",".join(r["score"] for r in rows() if r["step"] == a.step and r["event"] == "ITERATION" and r["score"]))
    elif a.cmd == "resume":
        done = {r["step"] for r in rows() if r["event"] == "DONE"}
        for s in steps():
            if s["id"] not in done:
                last = [r for r in rows() if r["step"] == s["id"]]
                print(f"RESUME AT: {s['id']} - {s['title']}  [{s['kind']}]" + (f"\n  last event: {last[-1]['event']} iter={last[-1]['iter']} score={last[-1]['score']}" if last else "\n  not started"))
                print(f"  score history: {','.join(r['score'] for r in last if r['event']=='ITERATION' and r['score'])}")
                return
        print("PIPELINE COMPLETE: every step has a DONE event.")

if __name__ == "__main__":
    main()
