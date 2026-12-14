---
name: complexity-routing
description: E2 Step 2 - six scoring dimensions, six conversion modes, routing rules applied in order, ordering, and the five modernization-plan artifacts.
---
# Plan: score, route, order

Step 0: `python3 tools/routing_score.py` -> `e2/raw/routing-scores.json` (+ `-raw.md`). Four dimensions are mechanical; you fill the other two and confirm/override the complexity proxy (say which).

| Dimension (1-5; module total 6-30) | Source |
|---|---|
| Coupling / fan-in-out | code graph, percentile within run |
| Test coverage today | gap = 1 - files-with-tests/files (E1 coverage map) |
| Behavioural complexity | script PROXY (lines, branch density) - confirm or override against functional specs |
| Compliance sensitivity | 5 if any module file is in a PII/regulated flow else 1 |
| Framework gap | YOU: distance from legacy framework to target stack (target-architecture §4) |
| NFR criticality | YOU: from §6 budgets (marker-only NFR = flag, don't guess high/low silently) |

## Six modes
Automated transform - Rewrite - Strangler - Lift-and-shift - Rewrite with compliance review - Exclude/Defer.
## Rules, in order
1. On the dead-code exclusion list (module/file level) -> **Exclude**, stop. 2. Compliance sensitivity 5 -> **Rewrite with compliance review**. 3. Otherwise the **least disruptive** mode the scores allow. Do NOT default to Rewrite. Publish the reasoning per row.
## Ordering
Shared/core modules first, then low-risk transforms. Strangler-fig needs its facade and flags before dependents convert. Respect graph dependencies; a module never precedes what it calls.

## Artifacts
- `complexity-routing-table.md` - `| Module | Features | Coupling | Coverage | Complexity | Compliance | Framework gap | NFR criticality | Mode | Reasoning |` - one row per module, exactly once, **no blank dimension (an incomplete row is not published)**, `Features` = the FEAT ids living there (feature-to-module bridge).
- `modernization-plan.md` - strategy, **EPICs (created here; E1 produces no backlog)**, sprint plan, Known Gaps.
- `task-backlog.md` - `| Id | EPIC | Modules | Dependencies | Milestone | Estimate | Acceptance criterion | Evidence |`; every task has an AC and an evidence link.
- `risk-register.md` - `| Risk | Category | Severity | Module | Action | Owner role |`; action concrete, not a restatement.
- `token-spend-forecast.md` - per-module ceilings, cache targets, batch groupings; formula stated and labelled *illustrative*.
Checks (orchestrator runs, you pre-run): `python3 tools/check.py routing` and `traceability`.
