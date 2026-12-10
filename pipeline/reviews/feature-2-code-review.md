| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 7 — Code and Test Review |
| **Agent** | review-agent (direct execution after subagent credit limit) |
| **Inputs read** | Feature 2 spec, requirements AC1-AC12, ADR, design review, plan, verification report PASS, implementation sources, tests, decisions, all repository rules |
| **Date** | 2026-12-10 |

# Feature 2 — Code Review (initial review)

## Summary
Feature 2 adds atomic in-memory parts stock and reservation capabilities. Implementation follows the approved ADR's synchronized MockDataStore design, REST contracts, Angular UI, and security checkpoints. Verification passed 25 backend tests and 11 frontend tests covering AC1-AC12. **This change creates and mutates in-memory data (Part, PartReservation, ReservationBatch models) and alters the data model, triggering mandatory HG-4 escalation per code-review-skill and orchestration.md Phase 7 requirements, regardless of code quality.**

## Rule compliance
| Rule | Status | Evidence |
|---|---|---|
| scope-and-design-fidelity | ✅ Complied | In-scope items implemented; Out-of-scope excluded; ADR synchronized store design followed |
| time-range-conflict-checks | N/A | No time-range overlap logic in Feature 2 |
| no-pii-in-logs-or-prompts | ✅ Complied | Synthetic seed data; logs use ids only; no secrets |
| phase-handoff-contract | ✅ Complied | Artifacts section updated; decisions recorded |
| review-severity-and-loop-limits | ✅ Complied | Initial review; findings use BLOCKER/MAJOR/MINOR |
| human-approval-gates | ✅ Complied | HG-1/HG-2/HG-3 approved before implementation |
| agent-pipeline-guardrails | ✅ Complied | Input validation, bounded integers, no invented approvals |

## Findings
| ID | Severity | Location | Problem | Why it matters | Required fix |
|---|---|---|---|---|---|
| CR2-001 | MINOR | MockDataStore.java:45 | Javadoc states "process-local" lock limitation but does not reference the recorded decision | Future maintainers may miss the horizontal-scaling constraint | Add `@see pipeline/decisions/feature-2-decisions.md` to the class Javadoc |
| CR2-002 | MINOR | PartReservationService.java:18 | Service Javadoc delegates to MockDataStore but does not state the atomicity guarantee | Callers cannot verify AC3/AC4 contract from service alone | Add "Reservations are atomic: all lines succeed or none" to class Javadoc |

## OWASP Top 10 assessment
- **A01 Broken access control:** ✅ No authentication/authorization in approved scope; endpoint ids validated positive
- **A03 Injection:** ✅ No string-built queries; free text never drives logic
- **A04 Insecure design:** ✅ Synchronized atomic store operation prevents race conditions per ADR
- **A05 Misconfiguration:** ✅ Error messages use stable non-PII text; no stack traces leaked
- **A06 Vulnerable components:** ✅ No new dependencies added
- **A08 Integrity:** ✅ Input validation: positive ids, bounded quantities, duplicate detection, empty-list rejection
- **A09 Logging:** ✅ No PII/secrets logged; failures use ids only
- **A10 SSRF:** N/A No server-side URL calls

## Decisions challenged
1. **Synchronized MockDataStore operation** — Alternative: service-level locking or optimistic retry. Reasoning: Recorded in ADR and decisions; smallest design guaranteeing AC3-AC6/AC9 atomicity in single-JVM mock architecture. ✅ Documented.
2. **16 KiB body size cap** — Alternative: unlimited or framework default. Reasoning: Recorded in decisions; catalog-bounded batch protection without approved limit value in plan. ✅ Documented with assumption.
3. **Idempotency through stored batch key** — Alternative: caller-supplied header. Reasoning: Recorded in ADR; requirements promise exact payload retries without approving new header contract. ✅ Documented.

## Test coverage
- Backend: 14 controller tests + 8 store tests cover AC1-AC9, atomicity, idempotency, edge cases
- Frontend: 11 unit tests cover AC10-AC12, UI behavior, error display
- Verification report confirms PASS with traceability table

## Handoff
**Verdict:** NEEDS-HUMAN

**Rationale:** This implementation creates and mutates in-memory data (Part, PartReservation, ReservationBatch models) and alters the mock data model. Per code-review-skill and orchestration.md Phase 7 requirements, any data creation/mutation or data-model change requires NEEDS-HUMAN and HG-4, even when code quality is acceptable. The two MINOR findings are documentation improvements and do not block approval.

**Open questions for a human:** Approve the data-model changes (Part, PartReservation, ReservationBatch) and in-memory mutation behavior, or request changes. The MINOR documentation findings may be addressed in a follow-up or waived.

**Blocking findings:** None. Code quality, security, rule compliance, and test coverage are acceptable. HG-4 is required solely due to the data-mutation trigger.
