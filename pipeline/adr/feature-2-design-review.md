# Feature 2 — ADR Design Review (cycle 1)

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Reservation |
| **Phase** | 3 — Design Review |
| **Agent** | design-reviewer-agent (pipeline mode, performed directly due to credit limit) |
| **Inputs read** | pipeline/adr/feature-2-adr.md; pipeline/features/feature-2-parts-reservation.md; pipeline/requirements/feature-2-requirements.md (AC1-AC17, Confirmed decisions Q1-Q7); pipeline/approvals/feature-2-approvals.md (HG-1 APPROVED); pipeline/decisions/feature-1-decisions.md; pipeline/decisions/feature-2-decisions.md; .github/rules/*.md; .github/skills/design-review-skill/SKILL.md; .github/rules/review-severity-and-loop-limits.md; .github/rules/scope-and-design-fidelity.md; backend/src/main/java/com/serviceforge/{controller/JobController, service/TechnicianAvailabilityService, data/MockDataStore, dto/ApiError, dto/BookJobRequest, model/Job}.java |
| **Date** | 2026-12-11 |

## Test cases vs. ADR coverage

| Case | Expected outcome | ADR coverage |
|---|---|---|
| AC1: GET /api/parts/1 | 200 with id, sku, name, quantityAvailable | Covered: API contract specifies exact response shape; PartController + PartService.findPart + MockDataStore.findPart |
| AC2: GET /api/parts/999 | 404 ApiError naming the id | Covered: API contract specifies message "No part with id {id}" |
| AC3: GET /api/parts/2 (zero stock) | 200 with quantityAvailable 0 | Covered: zero is valid; no special case needed |
| AC4: Valid single-line reservation | 201, stock reduced by 2 | Covered: check 7 decrements and appends; response array format specified |
| AC5: Valid multi-line reservation | 201, both parts reduced | Covered: check 7 runs over all lines inside one lock |
| AC6: Quantity exceeds stock | 409 ApiError, no change | Covered: check 6 runs before any write; message "Insufficient stock for part {partId}: requested {quantity}, available {quantityAvailable}" |
| AC7: Multi-line with one insufficient | 409 ApiError, no line applied | Covered: check 6 runs over all lines before check 7; all-or-nothing |
| AC8: Unknown jobId | 404 ApiError, no change | Covered: check 2; message "No job with id {jobId}" |
| AC9: Unknown partId | 404 ApiError, no change | Covered: check 4; message "No part with id {partId}" |
| AC10: Job status COMPLETED | 409 ApiError, no change | Covered: check 3; message "Job {jobId} is {status}; parts can only be reserved for SCHEDULED jobs" |
| AC11: Job status CANCELLED | 409 ApiError, no change | Covered: check 3 |
| AC12: Empty or missing parts list | 400 ApiError, no change | Covered: @NotEmpty on ReservePartsRequest.parts; controller-local handler |
| AC13: Invalid quantity or duplicate partId | 400 ApiError, no change | Covered: @Min(1) on quantity; duplicate partId rejected in PartsReservationService before store access |
| AC14: Repeat reservation same job+part | 409 ApiError, no double-count | Covered: check 5 |
| AC15: 10 concurrent requests, 5 units | Exactly 5 succeed, 5 fail 409; never negative | Covered: one lock guards checks 2-7 and findPart; Part is immutable |
| AC16: Feature 1 contracts unchanged | POST /api/jobs and Job model unchanged | Covered: controller-local handlers; Job unchanged; existing MockDataStore signatures kept |
| AC17: PII-free records and logs | Only ids in PartReservation and messages | Covered: PartReservation has four fields; messages carry ids only |
| DoD (1): Part model, seeded | Three parts seeded | Covered: Part model; MockDataStore.seed() adds three parts with AC table values |
| DoD (2): GET 200 and 404 | As AC1-AC3 | Covered |
| DoD (3): Valid reservation 201, stock reduced | As AC4-AC5 | Covered |
| DoD (4): Insufficient stock 409, no line applied | As AC6-AC7 | Covered |
| DoD (5): Unknown job or part 404 | As AC8-AC9 | Covered |
| DoD (6): COMPLETED/CANCELLED 409 | As AC10-AC11 | Covered |
| DoD (7): Invalid body 400 | As AC12-AC13 | Covered |
| DoD (8): Repeated reservation 409 | As AC14 | Covered |
| DoD (9): Concurrency never below 0 | As AC15 | Covered |
| DoD (10): Feature 1 unchanged | As AC16 | Covered |
| DoD (11): PII-free | As AC17 | Covered |
| Edge: Zero stock | 409 for any quantity ≥1 | Covered: check 6 |
| Edge: Exact remaining stock | Succeeds, leaves 0 | Covered: check 6 uses ≤ |
| Edge: Retry after success | 409, not 201 replay | Covered: check 5 |
| Edge: Concurrent oversell prevention | AC15 | Covered |
| Edge: Fractional quantity 1.5 | 400 (confirmed by human) | Covered: ADR Handoff confirms disabling ACCEPT_FLOAT_AS_INT |
| Q1: Endpoint shape | POST /api/jobs/{jobId}/parts-reservations | Covered: API contract |
| Q2: Insufficient stock response | 409 all-or-nothing | Covered: check 6 before check 7 |
| Q3: Idempotency | Not idempotent, repeat 409 | Covered: check 5 |
| Q4: Eligible jobs | Only SCHEDULED | Covered: check 3 |
| Q5: Validation scope | Controller-local, POST /api/jobs unchanged | Covered: no @ControllerAdvice |
| Q6: Read and UI scope | No reservation GET/list/cancel, no UI | Covered: only GET /api/parts/{id} and POST reservation |
| Q7: Concurrency | Serialised check-and-decrement | Covered: one lock |

## Findings

| ID | Severity | ADR section | Problem | Why it matters | Required change |
|---|---|---|---|---|---|
| DR1 | MINOR | Decision / Spring Boot backend | Non-numeric jobId or partId in path returns 400 through MethodArgumentTypeMismatchException, but the ADR says this is "within Q5 scope; not stated in the requirements". | The requirements do not explicitly call for 400 on non-numeric ids, and the existing JobController does not handle this case. Consistency is good, but this is not a DoD item or AC. | Optional: add a test case for non-numeric ids, or accept that Spring's default 400 is sufficient. Not a blocker. |
| DR2 | MINOR | Decision / MockDataStore | The ADR says "existing save, getJobsForTechnician, and getAllJobs run inside synchronized (lock)" but does not state whether nextJobId() is also synchronized. | If nextJobId() is not synchronized, two concurrent job creations could get the same id. Feature 1 does not test concurrency, so this is not a Feature 2 blocker. | Optional: clarify whether nextJobId() is synchronized, or accept that Feature 1 concurrency is out of scope. |

## Verdict reasoning

All 11 DoD items and all 17 acceptance criteria map to concrete design elements in the ADR. The API contract is complete with exact status codes, ApiError messages, and response shapes. The check order (1-7) ensures all-or-nothing behaviour: checks 1-6 run before any write in check 7, so a refused request changes no stock and creates no reservation. The single lock in MockDataStore guards jobs, parts, and reservations, preventing AC15 oversell. The controller-local @ExceptionHandler approach keeps POST /api/jobs unchanged per AC16 and Q5. The fractional quantity question is confirmed by the human. The Reason section names two concrete rejected alternatives (per-part AtomicInteger with rollback, and reservedParts list on Job). The Impact section has exactly one falsifiable risk (a future MockDataStore method skipping the lock) with handling (immutable Part, no public raw list accessors, repeated AC15 test rounds, and a design revisit trigger).

The two findings are MINOR: DR1 is a consistency note on non-numeric id handling, and DR2 is a clarification request on nextJobId() synchronization. Neither blocks implementation. No BLOCKER or MAJOR findings.

## Handoff
**Verdict:** READY
**Open questions for a human:** None.
**Blocking findings:** None.
