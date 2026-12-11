---
name: nfr-compliance-baseline
description: Formats and locking rules for nfr-baseline.md and compliance-map.md, including NEEDS-EVIDENCE and PII flow tracing.
---
# NFR baseline and compliance map (both written `Status: locked`)

## `scan/nfr-baseline.md`
Header line `Status: locked`. Table `| ID | Category | Target | Measured how / where | Evidence |` with ids `NFR-001...`.
- Targets only where the repo MEASURES or CONFIGURES them (timeouts, pool sizes, retry counts, SLA constants, load-test files, alert thresholds) - cite `file:Lstart-Lend`.
- Anything else: `Target: NEEDS-EVIDENCE` and say what measurement would settle it. **Never invent a plausible SLA.**
- Cover: performance, availability, scalability, security, data retention, observability, accessibility, localisation.

## `scan/compliance-map.md`
Header `Status: locked`. Present even if empty (state "no regulated data found" + what you searched).
One block per flow `PII-001`: field -> **capture** (file:line) -> **processing** -> **storage** (table/column or file) -> **transmission** (every outbound boundary from the code graph) -> **deletion/retention** if any. Start from `raw/pii-hits-raw.md`, then follow the data - a regex hit is a lead.
Each flow lists the repo files involved as backticked paths (the routing script uses them for compliance sensitivity).

## Locked means
Later phases consume, never re-derive. Only a human-approved revision recorded in the status line may change either file. Missing NFR = a risk for E2 to flag, not a target to invent.
