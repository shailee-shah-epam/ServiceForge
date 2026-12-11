# Requirements — Feature 2: Parts Reservation

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Reservation (Jira EPMINAI-6308, "check stock, reserve parts for a scheduled job") |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent (pipeline mode) |
| **Inputs read** | pipeline/orchestration.md; .github/rules/*.md (all 9 files); pipeline/approvals/feature-2-approvals.md (HG-1 REJECTED, revision); pipeline/decisions/feature-1-decisions.md; pipeline/features/feature-1-technician-availability.md; .claude/skills/spec-generation-skill/SKILL.md; .github/skills/requirements-generation-skill/SKILL.md; .github/skills/spec-generation-skill was not found and was substituted by .claude/skills/spec-generation-skill; pipeline/state/orchestration-progress.json; pipeline/bugs_finding/bug-findings.md (empty); backend/src/main/java/com/serviceforge/{model/Job, model/Technician, model/JobStatus, data/MockDataStore, service/TechnicianAvailabilityService, controller/JobController, controller/TechnicianController, dto/ApiError, dto/BookJobRequest}.java; backend/src/test/java/com/serviceforge/service/TechnicianAvailabilityServiceTest.java; Jira EPMINAI-6308 (read-only) |
| **Date** | 2026-12-11 |

Derived from pipeline/features/feature-2-parts-reservation.md. If anything here conflicts with the spec, the spec wins.

**Source of criteria (F3):** Jira EPMINAI-6308 has no acceptance criteria. Every acceptance criterion below is derived from the ticket scope text ("check stock, reserve parts for a scheduled job") and the Feature 1 conventions (`AGENTS.md`, `.github/rules/`), not from ticket text.

## User stories
1. **As a dispatcher**, I want to see how many units of a part are available, so I know whether a job can be fulfilled before I commit parts to it.
2. **As a dispatcher**, I want to reserve parts for a job that is already booked, so the stock is held for that job and cannot be promised to another job.
3. **As a dispatcher**, I want a reservation that is refused when stock is short, with a clear error, so I never reserve part of a kit and leave the job half-supplied.
4. **As a technician**, I want the parts for my scheduled job to be reserved before I arrive, so I do not travel to a job without the parts it needs.

## Acceptance criteria
Synthetic seed data (assumed; the ticket does not specify seed values) used in every row: part `id=1` SKU `SKU-100` "Test Filter", `quantityAvailable=5`; part `id=2` SKU `SKU-200` "Test Valve", `quantityAvailable=0`; part `id=3` SKU `SKU-300` "Test Gasket", `quantityAvailable=10`. Job `id=1` is the seeded Feature 1 job for technician 1 with status `SCHEDULED`. Job `id=99` does not exist.

| # | Given | When | Then |
|---|---|---|---|
| AC1 | The application has started | `GET /api/parts/1` | 200; body has `id`, `sku`, `name`, `quantityAvailable` (5). No other fields are required. |
| AC2 | The application has started | `GET /api/parts/999` | 404; body is `ApiError` with a `message` that names the id |
| AC3 | Part 2 has `quantityAvailable` 0 | `GET /api/parts/2` | 200; `quantityAvailable` is 0 (zero is a valid stock level, not an error) |
| AC4 | Job 1 is `SCHEDULED`; part 1 has 5 available | `POST /api/jobs/1/parts-reservations` with `{"parts":[{"partId":1,"quantity":2}]}` | 201; body lists one reservation with `jobId` 1, `partId` 1, `quantity` 2; then `GET /api/parts/1` returns `quantityAvailable` 3 |
| AC5 | Job 1 is `SCHEDULED`; part 1 has 5 available, part 3 has 10 available | `POST` with lines `[{"partId":1,"quantity":2},{"partId":3,"quantity":4}]` | 201; `GET /api/parts/1` returns 3 and `GET /api/parts/3` returns 6 |
| AC6 | Job 1 is `SCHEDULED`; part 1 has 5 available | `POST` with `{"parts":[{"partId":1,"quantity":6}]}` | 409; body is `ApiError`; `GET /api/parts/1` still returns 5 and no reservation exists for job 1 |
| AC7 | Job 1 is `SCHEDULED`; part 1 has 5 and part 2 has 0 | `POST` with lines `[{"partId":1,"quantity":1},{"partId":2,"quantity":1}]` | 409; body is `ApiError`; part 1 still returns 5 and part 2 still returns 0 (no line is applied) |
| AC8 | Job id 99 does not exist | `POST /api/jobs/99/parts-reservations` with a valid body | 404; body is `ApiError`; no stock changes |
| AC9 | Job 1 is `SCHEDULED` | `POST` with `partId` 999 | 404; body is `ApiError`; no stock changes and no reservation created |
| AC10 | A job with status `COMPLETED` (created by a test setup) | `POST` for that job with a valid body | 409; body is `ApiError`; no stock changes |
| AC11 | A job with status `CANCELLED` (created by a test setup) | `POST` for that job with a valid body | 409; body is `ApiError`; no stock changes |
| AC12 | Job 1 is `SCHEDULED` | `POST` with `{"parts":[]}`, or with no `parts` field | 400; body is `ApiError`; no stock changes |
| AC13 | Job 1 is `SCHEDULED` | `POST` with a line whose `quantity` is 0, -1, or missing, or a `partId` listed twice in one request | 400; body is `ApiError`; no stock changes |
| AC14 | Job 1 has already reserved 2 units of part 1 (AC4) | `POST` for job 1 with `partId` 1 again | 409; body is `ApiError`; part 1 stays at 3 (no double reservation) |
| AC15 | Part 1 has 5 available | 10 concurrent `POST`s for 1 unit each on different `SCHEDULED` jobs | Exactly 5 return 201 and 5 return 409; `GET /api/parts/1` returns 0; it never returns a negative value |
| AC16 | Feature 1 test suite and running API | `POST /api/jobs` and `GET /api/technicians/1/jobs` are called as before | Response status codes and body shapes are unchanged from Feature 1. The `Job` model is unchanged. |
| AC17 | A reservation was created (AC4) | The reservation record and application logs are inspected | Record fields are only `reservationId`, `jobId`, `partId`, `quantity`. Logs contain ids only, with no customer name. |

## Edge cases
- **Zero stock** — a part with `quantityAvailable` 0 is returned as 0 by `GET` (AC3). Any reservation of it returns 409 (AC7).
- **Exact remaining stock** — reserving exactly `quantityAvailable` succeeds and leaves 0 (boundary). Reserving one more than that returns 409 (AC6).
- **Unknown job id** — 404 `ApiError`, no stock change (AC8).
- **Unknown part id** — 404 `ApiError`; the whole request is refused, including valid lines in the same request (AC9).
- **Job not `SCHEDULED`** — `COMPLETED` or `CANCELLED` returns 409 `ApiError`, no stock change (AC10, AC11).
- **Empty or missing `parts`** — 400 `ApiError` (AC12).
- **Quantity below 1, null, or non-integer** — 400 `ApiError` (AC13).
- **Duplicate `partId` within one request** — 400 `ApiError`, because it is ambiguous whether the lines should be summed (AC13).
- **Duplicate across requests** — a second reservation of the same part for the same job returns 409 and does not double-count (AC14). Confirmed under Q3.
- **Concurrent reservations** — two or more requests for the last units must not oversell; the store must serialise the check-and-decrement (AC15). Current `MockDataStore` uses a plain `ArrayList` and is not thread-safe; the design must address this.
- **Retried request after a timeout** — a retry of a successful request returns 409 instead of replaying the 201 (Q3).
- **Zero-length or negative quantity limits** — no upper bound on `quantity` other than available stock (Q5).
- **Validation failures on `POST /api/jobs`** — the existing `@Valid` failure on `BookJobRequest` has no `ApiError` handler today (Finding F2). The new endpoint must return `ApiError` for its own validation failures, without changing `POST /api/jobs` (AC16). See Q5.
- **Overlapping job times** — two `SCHEDULED` jobs may share a part; stock is a count, not a time window, so time overlap does not limit reservation. Feature 1 overlap behaviour is not changed here (Finding F1).

## Dependencies
- **Feature 1 `POST /api/jobs` flow** — reused: a reservation requires a job that exists in `MockDataStore` with status `SCHEDULED`, as created by `TechnicianAvailabilityService.bookJob(...)`. Job model and response are not changed.
- **Feature 1 decision "standard travel buffer per job is 45 minutes"** (`pipeline/decisions/feature-1-decisions.md`) — Feature 2 does not depend on it. Feature 2 does not compute travel time, and does not read or change `TRAVEL_BUFFER_MINUTES`.
- **Feature 1 decision "overlap detection compares exact start times, not intervals"** — Feature 2 does not depend on job time overlap or on the travel buffer. The Feature 1 decision-record mismatch (F1) is non-blocking here.
- **Convention `.github/rules/time-range-conflict-checks.md`** — applies only if a future feature reserves parts by time window. Not used here.
- **Convention `.github/rules/no-pii-in-logs-or-prompts.md`** — reservation records and logs carry ids only (AC17).
- **Convention `AGENTS.md` (backend)** — constructor injection; `ResponseEntity<T>` returns; `ApiError` for 400 and 404 errors; in-memory seeded data only.
- **Not a dependency**: Feature 1 technician availability calendar, travel buffer arithmetic, and the Angular frontend. They look related (same job, same mock store) but a reservation does not depend on the technician, the job time, or any UI.

## Metrics
- **Stock accuracy** — after any sequence of requests, `quantityAvailable` equals the seeded value minus the sum of all successful reservation quantities for that part (tester: compare `GET /api/parts/{id}` with the sum of 201 responses).
- **No oversell** — no `GET /api/parts/{id}` response ever shows a negative `quantityAvailable` under concurrent load (AC15).
- **Refusal cleanliness** — every 4xx reservation response leaves all stock values unchanged (tester: snapshot all parts before and after).
- **Contract stability** — the Feature 1 test suite passes with no edits to its assertions (tester: run `TechnicianAvailabilityServiceTest` and the controller tests).

## Confirmed decisions
Source for all rows: HG-1 rejection note ("Resolve blocking and confirming all questions"). Each answer is the default stated in the prior revision, adopted as confirmed. Tag: "Confirmed (HG-1 rejection note: confirm all questions; default adopted)".

- **Q1 — Endpoint shape.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): `POST /api/jobs/{jobId}/parts-reservations` with body `{"parts":[{"partId":n,"quantity":n}]}`; reservations are separate in-memory records linked by `jobId`; the `Job` model is unchanged.
- **Q2 — Insufficient stock.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): 409 with `ApiError`, all-or-nothing for the whole request (AC6, AC7); partial reservation is out of scope.
- **Q3 — Idempotency.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): not idempotent; a repeat `POST` for the same job and part returns 409 and does not replay the earlier 201; no idempotency key (AC14).
- **Q4 — Eligible jobs.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): only `SCHEDULED` jobs are eligible; `COMPLETED` and `CANCELLED` return 409 (AC10, AC11).
- **Q5 — Validation scope.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): the new controller returns `ApiError` for its own 400 errors; `POST /api/jobs` is unchanged and no global exception handler is added; there is no maximum quantity per line other than available stock (AC12, AC13, AC16).
- **Q6 — Read and UI scope.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): no reservation `GET`, listing, or cancel endpoint; no Angular UI in this feature.
- **Q7 — Concurrency.** Confirmed (HG-1 rejection note: confirm all questions; default adopted): the in-memory store serialises the check-and-decrement so `quantityAvailable` never goes below 0; `MockDataStore` thread-safety is in scope for this feature only as needed for AC15.

## Definition of Done to acceptance criteria mapping
| DoD (spec) | Acceptance criteria |
|---|---|
| (1) `Part` model and seeded parts | AC1, AC3 (seed values in the header of the table) |
| (2) `GET /api/parts/{id}` 200 and 404 | AC1, AC2 |
| (3) Valid reservation 201 and stock reduced | AC4, AC5 |
| (4) Insufficient stock 409, no line applied | AC6, AC7 |
| (5) Unknown job or part 404, no stock change | AC8, AC9 |
| (6) `COMPLETED` or `CANCELLED` job 409 | AC10, AC11 |
| (7) Invalid body 400, no stock change | AC12, AC13 |
| (8) Duplicate reservation 409 | AC14 |
| (9) Concurrency never below 0 | AC15 |
| (10) Feature 1 response shapes unchanged | AC16 |
| (11) Record fields and PII-free logs | AC17 |

## Handoff
**Verdict:** READY
**Open questions for a human:** None outstanding; Q1-Q7 confirmed under HG-1 rejection note (see Confirmed decisions above).
**Blocking findings:** None.
- **F1 (non-blocking, Feature 1 record mismatch).** `pipeline/decisions/feature-1-decisions.md` says the overlap defect is "fixed", but `TechnicianAvailabilityService.bookJob(...)` still uses exact start-time matching and does not apply `TRAVEL_BUFFER_MINUTES`. Feature 2 does not depend on either behaviour (spec, Depends on and Out of scope). Correcting the Feature 1 record is a separate human-owned action; no Feature 1 file is edited in this phase.
- **F2 (non-blocking, resolved).** Feature 1 `@Valid` failures on `POST /api/jobs` return a default body, not `ApiError`. Out of scope for this feature, confirmed by Q5; `POST /api/jobs` is unchanged.
- **F3 (non-blocking, resolved).** The Jira ticket EPMINAI-6308 has no acceptance criteria. The criteria in this file are derived from the ticket scope text and the Feature 1 conventions, as stated in the header.
