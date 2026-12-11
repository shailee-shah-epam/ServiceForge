# Rule: every phase hands off through one artifact with a machine-readable verdict

## Why this exists
The pipeline has ten phases run by different agents. Without a strict contract, a phase guesses what the previous one meant, or two phases edit the same file. Ten phases only stay governable if every hand-off is a file a human can read and an orchestrator can route on.

## The rule
This contract governs pipeline execution. For standalone agent calls, follow the role's artifact format and include a verdict and available inputs, but do not wait for a previous phase's handoff or an orchestrator. Mark the artifact standalone and identify missing evidence. A standalone artifact does not complete a pipeline phase or imply approval; the orchestrator must independently validate it when a pipeline uses it.

1. **Read before acting.** A phase reads the previous phase's artifact, every `.github/rules/*.md`, and the `pipeline/decisions/*.md` files the spec depends on.
2. **One artifact per phase.** Write exactly the artifact assigned in `pipeline/orchestration.md`. Never edit another phase's artifact. (Only exception: the developer-agent appends to the spec's "Artifacts this feature touches", and architect-agent revises its own ADR.)
3. **Header + Handoff block.** Every artifact starts with this table and ends with a `## Handoff` section:

```markdown
| Field | Value |
|---|---|
| **Feature** | N — <name> |
| **Phase** | <number and name> |
| **Agent** | <agent name> |
| **Inputs read** | <paths> |
| **Date** | YYYY-MM-DD |

## Handoff
**Verdict:** <one verdict word from the phase's allowed list>
**Open questions for a human:** <list, or "None">
**Blocking findings:** <list, or "None">
```

4. **Stop on bad input.** Missing, empty, or self-contradictory input → write `Verdict: BLOCKED` with the reason and stop. No guessing, no silent fallback.
5. **Short reply.** The agent's final message to the orchestrator is at most 10 lines: artifact path, verdict, blocking findings.
6. **Controlled publication.** In pipeline mode, only the PR agent may stage, commit and push the explicitly approved feature changes during Phase 8 preparation, with appropriate authorization and the safeguards in `pipeline/orchestration.md`. It may create a GitHub PR through MCP only after HG-5. Other agents do not commit or push; standalone drafts do not authorize either action.
