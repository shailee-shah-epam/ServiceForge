---
name: scoring-and-return-signal
description: The score rubric, the gate, the three auto-reject findings, and the exact machine-parsed RETURN block every producer and validator ends with.
---
# Scoring, gates, and the return signal

## The return block (parsed by `tools/gate.py`, not read)
Every validator report ends with exactly this block. Producers end with it too (status only, no score).
```
<<RETURN>>
status=OK              # OK | FAILED  (FAILED is the only valid status if you made no write/edit call)
score=96               # 0-100 headline; the orchestrator RECOMPUTES it from dimensions
dimensions=source_accuracy:97,format:95,completeness:96,diagram:NA
critical=invented:0,incorrect:0,missing:0
findings=fixable:2,human:0
iteration=3
previous_score=94
<<END>>
```
Findings in the body are tagged `[fixable-by-agent]` or `[requires-human]`, with severity, and name the file:line that disproves the claim.

## E1 rubric (Analyse, Specify, Document) - weights
source_accuracy 35% (largest) - format 25% - completeness 25% - diagram 15% (or `NA`; weights renormalise).
**Gate: score >= 95, no dimension < 90.** Within 5 points below -> REVISION (not rejection). Caps: 10 loops early phases, 6 later. Three stagnant/degrading rounds (<= 1 point gain) escalate immediately.

## E2 Step 1 rubric - weights
requirement_coverage 30% - constraint_realism 25% - internal_consistency 20% - traceability 15% - clarity 10%.
**Gate: >= 85 with zero hard-fails.** Cap 5, then escalate to the human, gate marked best-effort with findings attached. Each round of human changes resets the iteration count. Cross-artifact inconsistency (architecture vs C4 vs ADR log naming) is a **hard fail**, not a finding to note.

## Three findings that reject at ANY score
- **INVENTED** - no basis anywhere in the codebase (or, in E2, in E1's corpus / a guideline / a stated preference).
- **INCORRECT** - contradicted by the source it cites (or an assumption labelled a confirmed fact).
- **MISSING** - a real capability, PII flow, or baseline NFR left undocumented.
One critical finding beats a perfect score. Do not soften this rule.

## Calibration
- Missing fields cap source_accuracy at 60 (domain). A citation to a file that does not exist is INVENTED.
- If a first draft scores > threshold with zero findings, say what you checked to be sure; suspicion is part of the job.
