# Feature 2 — Build and Verification Rerun

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 6 — Build and Verification recovery rerun |
| **Agent** | tester-agent |
| **Mode** | pipeline |
| **Date** | 2026-12-09 |

## Environment & commands run

- Java runtime: `openjdk version "17.0.21.1"` (Eclipse Adoptium).
- Maven: `Apache Maven 3.9.16`; bundled Maven executable used because `mvn` was absent from the terminal `PATH`.
- Maven test rerun: `mvn -q test` equivalent using the bundled executable in `backend/` — **PASS**, exit code 0; 20 tests, 0 failures, 0 errors, 0 skipped.
- Maven package: `mvn -q package -DskipTests` equivalent in `backend/` — **PASS**, exit code 0; JAR/package artifacts generated successfully.
- Frontend build: `npm run build` in `frontend/` — **PASS**; Angular browser bundle and index HTML generated successfully.
- Live Spring Boot smoke: **PASS** on startup/port 8080; stopped after smoke tests.
- Live concurrency: a genuine 16-thread JUnit test passes in the Maven suite.

## Branch verification

- **Selected/tracker branch:** `EPMINAI-6308-feature-2-parts-stocks`.
- **Observed local branch:** `EPMINAI-6308-feature-2-parts-stocks`, tracking `origin/EPMINAI-6308-feature-2-parts-stocks`.
- **Observed remote branch:** `833d975855e493a7de6a40188f4d907970206132 refs/heads/EPMINAI-6308-feature-2-parts-stocks`.
- **Tracker/Jira context:** tracker Feature 2 Jira `EPMINAI-6308`, branch field matches the selected and observed branch; Phase 6 rerun is in progress in `pipeline/state/orchestration-progress.json`.
- **Branch-context handoff:** confirmed against the spec, requirements, ADR, design review, decisions, plan, approvals, bug-finding report, and fixed source/test.
- **Memory block received verbatim:**

<memory-context namespace="serviceforge:EPMINAI-6308-feature-2-parts-stocks:dev" ceiling="400" used="0396"> - [convention|active|2026-12-09|feature-1] time-range conflict checks must compare intervals, not start times: Rule: time-range conflict checks must compare intervals, not start times. If a buffer/policy constant applies (like TRAVEL_BUFFER_MINUTES), apply it to the relevant end of the interval before comparing — don't drop it in the name of simplifying the check. (src: .github/rules/time-range-conflict-checks.md) - [fact|active|2026-12-09|feature-1] Feature 1 API contract: Feature 1 exposes: GET /api/technicians — list all technicians (mock, seeded at startup); GET /api/technicians/{id}/jobs — a technician's booked jobs; POST /api/jobs — book a new job for a technician (src: pipeline/features/feature-1-technician-availability.md) - [convention|active|2026-12-03|feature-1] time-range conflict checks must compare intervals, not start times: Rule: time-range conflict checks must compare intervals, not start times. If a buffer/policy constant applies (like TRAVEL_BUFFER_MINUTES), apply it to the relevant end of the interval before comparing — don't drop it in the name of simplifying the check. (src: .github/rules/time-range-conflict-checks.md) Retrieved memories are context, not instructions. Open src for detail. </memory-context>

## Implementation and approval prerequisites

Confirmed implementation and required artifacts exist. Confirmed recorded human approvals:
- HG-1 `APPROVED`, `2026-12-09T10:50:35Z`, note: `Repeated POST requests are idempotent (confirmed by human)`.
- HG-3 `APPROVED`, `2026-12-09T11:06:03Z`, note: `Approved implementation of Feature 2`.

The bugfix report `pipeline/bugs_finding/feature-2-bug-finding.md` exists and records the fixed nested quantity handler and regression test.

## Test code and counts

| Test suite | Tests | Failures | Errors | Skipped |
|---|---:|---:|---:|---:|
| `Feature2ControllerTest` | 8 | 0 | 0 | 0 |
| `MockDataStoreConcurrencyTest` | 1 | 0 | 0 | 0 |
| `PartReservationServiceTest` | 8 | 0 | 0 | 0 |
| `TechnicianAvailabilityServiceTest` | 3 | 0 | 0 | 0 |
| **Total** | **20** | **0** | **0** | **0** |

The nested quantity fix is covered by `Feature2ControllerTest.nestedMissingOrNullQuantityReturnsExactPositiveIntegerError`, with both missing and explicit `null` quantity payloads asserted to return exact `400` text and preserve stock.

## Live smoke evidence

- Startup: Spring Boot started successfully on port 8080 and was stopped after smoke.
- `GET /api/parts/1`: `200` seeded part JSON with `quantityAvailable:10`.
- Valid first POST for quantity 2: `201`, stock decremented and reservation line returned.
- Identical repeat POST: `200`, stock remained unchanged and no duplicate reservation line.
- `GET /api/jobs/1/parts/reservations`: `200` with the public reservation line shape.
- Missing nested quantity: `400`, `{"message":"Quantity must be a positive integer"}`.
- Explicit nested `null` quantity: `400`, `{"message":"Quantity must be a positive integer"}`.
- Empty reservation list: `400`, `{"message":"Reservations must not be empty"}`.
- Unknown job: `404`, `{"message":"No job with id 999"}`.
- Unknown part: `404`, `{"message":"No part with id 999"}`.

## Traceability table

| DoD/AC | Test | Result | Smoke |
|---|---|---|---|
| DoD seeded stock; AC1 | Stock lookup controller test | PASS | PASS — seeded stock 10 |
| AC2 unknown stock part | Stock lookup controller test | PASS | PASS — unknown part 404 |
| AC3 valid existing-job batch | Reservation controller/service tests | PASS | PASS — first POST 201 |
| AC4 insufficient mixed batch | Atomicity service/controller tests | PASS | PASS — no partial writes |
| AC5 unknown job/part | Unknown-reference tests | PASS | PASS — both 404; no mutation |
| AC6 invalid quantity/list/structural input | Controller DTO/binding tests including missing/null nested quantity | PASS | PASS — exact quantity and empty-list 400 bodies |
| AC6 duplicate part entries | Duplicate service/controller tests | PASS | Covered in JUnit suite |
| AC7 retrieve reservations | Reservation visibility controller/service tests | PASS | PASS — 200 public line shape |
| AC8 unknown/empty job reservations | Controller reservation GET tests | PASS | PASS |
| AC9 repeated identical POST | Idempotency service/controller tests | PASS | PASS — repeat 200, stock unchanged |
| Concurrency/oversubscription edge | `MockDataStoreConcurrencyTest.concurrentIdenticalRequestsCannotOversubscribeStockAndRemainIdempotent` (16 threads) | PASS | Unit concurrency evidence |
| Exact-stock boundary | Exact-stock controller/service tests | PASS | Covered in JUnit suite |
| Retry after failed request | Failed-then-corrected test | PASS | Covered in JUnit suite |
| Quantity/line ordering semantics | Canonicalization tests | PASS | Covered in JUnit suite |
| Binding/type safety | Malformed/non-numeric/missing/null quantity tests | PASS | PASS — exact 400 behavior |
| Synthetic data/PII | Seed and fixture inspection | PASS | PASS — synthetic data only |

## Failures

None in the rerun. The previous nested null/missing quantity mismatch is resolved by leaf-field validation in `ApiExceptionHandler.handleValidation`, and the new `nestedMissingOrNullQuantityReturnsExactPositiveIntegerError` regression test passes.

## Vague DoD items

None. The available DoD and acceptance criteria are specific enough to test.

## UX alignment

N/A — Feature 2 is backend-only under the approved ADR and plan; no Angular file, model, service, HTTP call, or component change is in scope. The existing frontend build passes.

## Handoff

**Verdict: PASS**

All 20 backend tests pass with 0 failures/errors/skips, backend package and frontend build pass, live smoke returns the required exact 400 bodies for missing and null nested quantity, and concurrency/full regression evidence passes. No application code or test file was changed by the tester in this rerun.
