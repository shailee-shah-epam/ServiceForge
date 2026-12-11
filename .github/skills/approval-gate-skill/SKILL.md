---
name: approval-gate-skill
description: Use whenever the pipeline reaches a human approval gate (HG-1 to HG-5). Explains how to present the decision, stop, read the recorded approval, and route on approve/reject. Used by the orchestrator and any agent asked to request approval.
---

# Approval Gate Skill

## Presenting a gate (≤12 lines, then STOP)
```
GATE HG-<n> — <name>  (feature N, Jira <ID>)
Artifact: <path>            Verdict from agent: <verdict>
What you are deciding: <one sentence>
Key points: <≤5 bullets: scope, risks, open questions, assumptions made>
Reply exactly `approve HG-<n> <optional note>` or `reject HG-<n> <reason>`.
```
First ensure the orchestrator has recorded the completed phase or escalation, so the tracker has captured its gate baseline. For HG-5, record the READY draft and its baseline while Phase 8 remains `awaiting_approval`, and verify its publication snapshot before presenting the gate. A human may request the gate in chat or CLI; present it and stop. The request itself is not a decision. After an explicit chat decision, append it using `python .github/tools/orchestration_progress.py record-approval N HG-<n> STATUS --note "<note or reason>"`, where `STATUS` is `APPROVED` or `REJECTED`; the command writes the UTC timestamp and appends the row to `pipeline/approvals/feature-N-approvals.md`. A human entering a decision through CLI uses this same recorder. Do not directly edit the approvals file or log ambiguous replies or silence.

## Reading the result
Read `pipeline/approvals/feature-N-approvals.md` (the last row for the gate wins). Only a new `APPROVED` row after the baseline counts. Verify the appended gate and status match the human's explicit decision. If the file or row is missing, stale, rejected, or unclear, report `BLOCKED`; never infer approval from an ambiguous chat reply or silence.

## Routing
- **approve** → append the explicit decision with `record-approval`, confirm the last recorded gate row, then resume using `pipeline/orchestration.md`; phase artifact completion is recorded separately from approval. For HG-2 or HG-4 escalation, resolve the failed review using the tracker.
- **reject HG-4** → run `reopen N 5 HG-4` to return to implementation. This reruns verification before review and resets the review retry counter; unresolved review findings request HG-4 again after two developer rework attempts.
- **reject other gates** → use the tracker's `reopen` command for the human's named phase; otherwise return to the phase that owns the artifact, passing the rejection reason as input. Rejections do not count toward automated loop limits.

## Never
Directly edit `pipeline/approvals/`, paraphrase a human's note into an approval, record a decision without explicit human input, or bundle two gates into one question. The Copilot hook blocks direct editing tools; use only the tracker recorder after an explicit human decision. If the recorder fails, stop as `BLOCKED` and report the error.
