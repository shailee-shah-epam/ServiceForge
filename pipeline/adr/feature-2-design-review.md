# Feature 2 — ADR Design Review (cycle 2)

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 3 — Design Review |
| **Agent** | design-reviewer-agent |
| **Inputs read** | `pipeline/adr/feature-2-adr.md`, `pipeline/adr/feature-2-design-review.md`, `pipeline/features/feature-2-parts-stock.md`, `pipeline/requirements/feature-2-requirements.md`, `pipeline/decisions/*.md`, all `.github/rules/*.md`, prior ADRs |
| **Date** | 2026-12-09 |

## Test cases vs. ADR coverage

| Case | Expected outcome | ADR coverage (Covered / Gap / N/A + why) |
|---|---|---|
| DR-1: reservation response mapping | POST and GET expose a consistent public reservation-line shape with part id, name, SKU, and reserved quantity; never `partName` | Covered — Section 2 now defines `ReservationLineResponse(id, name, sku, quantityReserved)`, maps `partId` to `id`, and requires the same DTO shape for POST and GET. |
| AC7: retrieve reservation lines | `200` with reserved part id, name, SKU, and quantity | Covered — the resolved mapping retains the part id and reserved quantity as `id` and `quantityReserved`, and Section 2 explicitly defines these fields. |
| All other cycle-1 cases | No new or unresolved design gaps | Covered / N/A — cycle 2 was scoped only to the DR-1 resolution and missed findings; no cycle-1 MINOR was re-raised. |

## Findings

| ID | Severity | ADR section | Problem | Why it matters | Required change |
|---|---|---|---|---|---|
| None | — | — | No unresolved BLOCKER or MAJOR remains in the DR-1 resolution or anything missed in cycle 1. | — | — |

## Verdict reasoning

DR-1 is resolved: the ADR now states an explicit `ReservationLineResponse` with `id`, `name`, `sku`, and `quantityReserved`, explicitly copies `partId` to `id`, and requires the same public shape for POST success and GET list responses. This removes the `partName` ambiguity and is traceable to AC7 even though the field names differ from the cycle-1 suggestion. A review of the remaining design found no missed BLOCKER or MAJOR; no cycle-1 MINOR is re-raised. Per the severity and loop rules, READY is appropriate.

## Handoff

**Verdict:** READY
**Open questions for a human:** None
**Blocking findings:** None
