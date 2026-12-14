---
name: validation-loop
description: Producer/validator loop protocol, surgical revision rules, and what a validator may and may not do.
---
# Validation loop

**Roles are deliberately asymmetric.** A producer writes. A validator re-opens the source itself and does NOT review the producer's reasoning. Validators never load adapter/recognition skills - checkers stay evidence-only. Validators never edit the artifact under review; the only edit permitted is the status line `draft -> validated`, and only on approval.

## Validator procedure
1. Read the artifact. 2. Sample per the agent's rule (e.g. 30% of entities, >= 10 claims). 3. For each sampled claim open the cited lines with `python3 tools/cite_check.py <doc> --show` or Read, and compare claim to code. 4. Hunt for MISSING: pick capabilities from the code graph / inventory and look for them in the artifact. 5. Write `modernization/<e1|e2>/reviews/<artifact>-iter<N>.md` ending in the RETURN block (see scoring-and-return-signal).

## Revision protocol (producer, iteration >= 2)
- Read ONLY the `Required Fixes` section of the named review. Do not regenerate from scratch. No unrelated improvements.
- Fix each finding at the cited location. Re-verify every changed claim against source before returning.
- Append `## Revision N` to the artifact's change log listing finding -> fix. If a finding is `[requires-human]`, do not fix it: list it under `## Escalations`.

## Orchestrator-side (never the producer's job)
`python3 tools/gate.py evaluate <review> --profile e1|e2 --phase early|late --history <scores>` -> APPROVED | REVISION | REJECTED | ESCALATE | FAILED. Log every iteration with `tools/status.py`.
