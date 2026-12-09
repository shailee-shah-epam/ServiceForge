# Rule: record explicit human decisions at approval gates

## Why this exists
"Agents execute, humans govern" only holds if an agent cannot invent or infer an approval. A human's explicit decision in chat or through the CLI must be appended to `pipeline/approvals/feature-N-approvals.md` before the pipeline resumes. The hook blocks direct file-editing tools; the orchestrator records decisions only through the sanctioned tracker command after receiving explicit human input.

## Gates
These gates govern feature pipeline execution. A standalone agent task does not request or wait for them, record a decision, or treat its output as an approval. Any later pipeline execution still requires the applicable recorded gates.

| Gate | After phase | Required | What the human is approving |
|---|---|---|---|
| HG-1 | 1 Requirements | Always | Spec + requirements: scope, out-of-scope, Definition of Done, Jira ticket ID if supplied |
| HG-2 | 3 Design Review | Conditional | Design, when the reviewer says NEEDS-HUMAN, the refine loop hit its limit, or the ADR touches data model / concurrency / a new dependency |
| HG-3 | 4 Planner | Always | Implementation plan — the last cheap checkpoint before pipeline implementation |
| HG-4 | 7 Code Review | Conditional | Any non-read-only data change (create/mutate/update/delete), any database/persistence/schema/data-model change, any security finding, a rule waiver, or unresolved blockers after the loop limit |
| HG-5 | 8 PR Generator | Always | The PR description and readiness for PR handoff |

## How a human approves
When a gate is requested in chat or CLI, present one explicit decision using `approve HG-3 <optional note>` or `reject HG-3 <reason>` (replace `HG-3` with the current gate), then stop. A request for approval is not itself a decision and must not create an approval row. After an explicit decision in chat, or when the human enters a decision through CLI, use the same tracker recorder:

```text
python .github/tools/orchestration_progress.py record-approval N HG-3 APPROVED --note "<optional note>"
python .github/tools/orchestration_progress.py record-approval N HG-3 REJECTED --note "<reason>"
```

The recorder appends the gate ID, `APPROVED` or `REJECTED`, a UTC timestamp, and the note to `pipeline/approvals/feature-N-approvals.md`. The last row for a gate wins, so a later rejection overrides an earlier approval. Do not directly edit the approvals file or record an ambiguous reply, silence, or a decision for a different gate.

## What agents and the orchestrator must do
- At a gate: summarise the artifact in at most 10 lines, link it, name the gate, and **stop**. Do not continue in the same turn.
- After a clear human decision in chat, use only the `record-approval` tracker command to append it; a human deciding in CLI uses the same command. Do not directly edit or move files under `pipeline/approvals/`.
- Verify the newly appended last row has the requested gate and status before resuming. Never claim an approval that is not in the log.
- On `reject HG-4`: run `reopen N 5 HG-4`, returning to implementation and then verification before review. This starts a fresh review retry loop; unresolved findings request HG-4 again after two developer rework attempts.
- On rejection of another gate: route back to the phase named in the human's note, or to the phase that owns the artifact if none is named.
- Conditional gates that are not triggered are noted in the orchestrator's status message ("HG-2 not required: <reason>"), not in the approvals log.
