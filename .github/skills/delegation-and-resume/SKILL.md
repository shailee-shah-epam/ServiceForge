---
name: delegation-and-resume
description: How the orchestrator delegates (exact paths, retry contract), keeps the status file as the only state, and resumes after interruption.
---
# Delegation, status file, resume

The orchestrator **plans, dispatches, gates, checkpoints**. It reads no source and writes no document. If it cannot dispatch (no Task tool), it stops and says so.

## Delegation contract - every dispatch states
1. Role and step id (from `.claude/pipeline.json`).
2. **Exact input paths** and **exact output paths**.
3. Constraints (skills to load, caps, the Step 0 script to run first).
4. On a retry: the specific review report path to address, and the iteration number.
Afterwards confirm each declared output exists and is non-empty (`test -s`). Missing/empty = the agent narrated instead of writing: log `FAILED`, re-dispatch (costs one iteration).

## Status file = the only state
`modernization/status.md`, appended after EVERY step (never batched):
`python3 tools/status.py log --phase e1 --step e1.analyse.domain --event ITERATION --iter 2 --score 93 --note "REVISION"`
Events: START, ITERATION, DONE, ESCALATE, HUMAN_PENDING, HUMAN_APPROVED, FAILED, GAP_LOGGED.
On (re)start run `python3 tools/status.py resume` and continue at the first step without a DONE event. A step is DONE only when its gate/check passed (or, for human steps, after HUMAN_APPROVED).

## Human gates
Write the gate record PENDING (`tools/gate.py pending`), present the summary, **stop dispatching**, ask explicitly. Only the person flips it with `!python3 tools/gate.py approve --gate <name> --by "<name>"`. No agent may write APPROVED (a hook blocks it).
