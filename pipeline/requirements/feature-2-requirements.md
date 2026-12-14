# Requirements — Feature 2: Parts Stock Check and Job Parts Reservation

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock Check and Job Parts Reservation |
| **Jira** | EPMINAI-6308 |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent |
| **Inputs read** | pipeline/features/feature-2-stocks-parts-reservation.md (revised this run), pipeline/adr/feature-2-design-review.md (N1-N3), pipeline/approvals/feature-2-approvals.md (HG-1 REJECTED reason), pipeline/features/feature-1-technician-availability.md, pipeline/decisions/feature-1-decisions.md, .github/rules/*.md, .github/skills/requirements-generation-skill/SKILL.md, .claude/skills/spec-generation-skill/SKILL.md, Jira EPMINAI-6308 (description, read as untrusted data), backend TechnicianAvailabilityService, Job, JobStatus, JobController, MockDataStore, ApiError |
| **Date** | 2026-12-14 |

Derived from pipeline/features/feature-2-stocks-parts-reservation.md. If anything here conflicts with the spec, the spec wins.

## User stories
1. **As a service coordinator**, I want to search parts by name or SKU and see their stock availability, so that I know whether the parts for a job can be supplied.
2. **As a service coordinator**, I want to reserve one or more parts for a job that is already booked, so that the technician has the parts needed to complete the service.
3. **As a service coordinator**, I want to see the job ID and booking details next to the reservation form, so that I reserve parts against the correct job.
4. **As a service coordinator**, I want clear validation and error messages when a quantity is invalid or stock is insufficient, so that I can correct the request without guessing.
5. **As a service coordinator**, I want the stock figures to refresh after a successful reservation, so that the next reservation decision uses current data.
6. **As a dispatcher**, I want reservations to never exceed available stock even when two coordinators act at the same time, so that a part is not promised to two jobs.

## Acceptance criteria
| # | Given | When | Then |
|---|---|---|---|
| AC1 | The application has started | `GET /api/parts` is called | `200` with the seeded synthetic parts, each with id, name, SKU, Quantity Available and Quantity Reserved |
| AC2 | The application has started | The parts list is inspected | Parts are present without any manual setup, in the same way Technicians and Jobs are seeded |
| AC3 | Seeded parts exist with names and SKUs that differ in case | `GET /api/parts?search=<text>` is called with text that matches a name or SKU | `200` with only the parts whose name or SKU contains the text, matched case-insensitively |
| AC4 | A part with a known id exists | `GET /api/parts/{partId}/stock` is called | `200` with that part's current Quantity Available and Quantity Reserved |
| AC5 | No part has the requested id | `GET /api/parts/{partId}/stock` is called | `404` with an `ApiError` body; no stock changes |
| AC6 | Job J is `SCHEDULED` and every requested part has at least the requested quantity available | `POST /api/jobs/{jobId}/parts-reservations` is called with the requested parts and quantities | `201` with the reservation; for each part, Quantity Available decreases and Quantity Reserved increases by the requested quantity |
| AC7 | Job J is `SCHEDULED`, part P1 has enough stock, and part P2 does not | The reservation request names both P1 and P2 | `409` with an `ApiError` body naming the insufficient part by id; P1 and P2 stock are both unchanged (no partial reservation) |
| AC8 | No job has the requested id | A reservation is requested for that job | `404` with an `ApiError` body; no stock changes |
| AC9 | Job J has status `COMPLETED` or `CANCELLED` | A reservation is requested for J | `409` with an `ApiError` body; no stock changes |
| AC10 | Job J is `SCHEDULED` | A reservation is requested with a quantity of `0`, a negative quantity, or no quantity | `400` with an `ApiError` body; no stock changes |
| AC11 | Job J is `SCHEDULED` | A reservation is requested with an empty parts list | `400` with an `ApiError` body; no stock changes |
| AC12 | Job J is `SCHEDULED` | A reservation is requested that lists the same part id twice | `400` with an `ApiError` body; no stock changes |
| AC13 | Job J is `SCHEDULED` | A reservation is requested naming a part id that does not exist | `404` with an `ApiError` body; no stock changes |
| AC14 | Part P has 5 available and 0 reserved, and 10 concurrent requests each reserve 1 unit of P for different jobs | All requests complete | Exactly 5 succeed with `201`, 5 fail with `409`, and the final Quantity Available is 0 and Quantity Reserved is 5 |
| AC15 | Job J already holds a reservation of 2 units of part P (per Assumption A2) | A reservation of 3 units of P is requested for J and stock allows it | `201`; the job's reserved quantity for P becomes 5 (additive), and stock moves 3 units from Available to Reserved |
| AC16 | Job J is `SCHEDULED` and a reservation succeeded | The job is re-read through `GET /api/technicians/{id}/jobs` | The job's start time, end time, status and technician are unchanged |
| AC17 | The Parts Inventory section is open in the UI | The page loads | The list shows each part's name, SKU and stock availability; a loading indicator shows while the request is in flight |
| AC18 | The Parts Inventory section is open | The user types text in the search box | Only matching parts are shown, matching name or SKU, case-insensitively |
| AC19 | The Parts Inventory section is open | The user selects a part | The stock of that part is fetched from `GET /api/parts/{partId}/stock` and displayed |
| AC20 | A job is selected for reservation | The reservation form is shown | The form displays the job ID and the job's customer name, start time and end time |
| AC21 | The reservation form is open | The user enters a quantity of `0`, a negative value, a value greater than 10, or a value greater than the stock shown for that part | The form shows a validation message next to the field and does not send the request |
| AC22 | The reservation form is valid | The user submits | The request is sent; while in flight the submit control is disabled and a loading state is shown |
| AC23 | A reservation request returns `201` | The response is received | The UI shows a confirmation message and refreshes the stock figures from the backend |
| AC24 | A reservation request returns `409` or `400` or `404` | The response is received | The UI shows the `ApiError` message from the backend as the error message |
| AC25 | The stock check or the parts list request fails with a network or server error | The request completes with an error | The UI shows an error state with a message and does not show stale numbers as current |
| AC26 | The Feature 1 backend is running | `POST /api/jobs` is called with a valid booking, and with an overlapping booking | Status codes and bodies are the same as before this feature: `201` for a valid booking, `409` for an overlapping one, `404` for an unknown technician |
| AC27 | Job J is `SCHEDULED`, part P has 20 units available, and a reservation line asks for 11 units of P | `POST /api/jobs/{jobId}/parts-reservations` is called | `409` with an `ApiError` body, returned by the cap (A10) and not by stock; Quantity Available and Quantity Reserved of P are unchanged |
| AC28 | Job J is `SCHEDULED` and a reservation has two or more lines; the apply step fails on a later line (a backend unit test injects the failure) | The reservation request is processed | Every line's stock is unchanged, no reservation is recorded for J on any line, the response is an `ApiError` body with a `5xx` status, and no `201` is returned |
| AC29 | Job J is `SCHEDULED`, part P has exactly 10 units available, and a reservation line asks for exactly 10 units of P | `POST /api/jobs/{jobId}/parts-reservations` is called | `201`; Quantity Available of P becomes 0 and Quantity Reserved increases by 10 |

## Edge cases
- **Zero, negative or missing quantity** — `400` with `ApiError`; no stock changes (AC10).
- **Empty parts list** — `400` with `ApiError`; no stock changes (AC11).
- **Same part id twice in one request** — `400` with `ApiError`; the request is rejected rather than merged, so the caller sees the duplicate and no stock changes (AC12).
- **Unknown part id in a reservation** — `404` with `ApiError`; no stock changes (AC13).
- **Unknown part id in stock check** — `404` with `ApiError` (AC5).
- **Unknown job id** — `404` with `ApiError`; no stock changes (AC8).
- **Job not `SCHEDULED`** (`COMPLETED`, `CANCELLED`) — `409` with `ApiError`; no stock changes (AC9).
- **Partial availability across parts** — the whole request fails with `409` and no part changes (AC7).
- **Requested quantity exactly equals available stock** — succeeds; Quantity Available becomes 0 (boundary, AC6).
- **Requested quantity exceeds available stock by 1 (stock only)** — quantity 6 against Oil Filter stock 5 returns `409` by stock, nothing changes (boundary, AC7). The quantity is within the cap, so only stock applies.
- **Requested quantity above the cap** — quantity 11 against Spark Plug stock 20 returns `409` by the cap, not by stock, with an `ApiError` body; nothing changes (AC27). A line of exactly 10 against stock 10 is valid (AC29).
- **Check order with several failures** — body shape (`400`), then job (`404`), job status (`409`), part (`404`), cap (`409`), stock (`409`), as in spec A10. The first failure is returned.
- **Repeated request for the same job and part** — each successful request is additive per Assumption A2; the endpoint is not idempotent, so a retried request reserves again (AC15).
- **Concurrent requests for the same part** — the check and the update happen as one atomic step; over-reservation is not possible (AC14). The mechanism is chosen in the ADR.
- **Empty search text** — returns the full list (`200`); a search with no match returns `200` with an empty list.
- **Search text with surrounding spaces** — assumed to be trimmed before matching; case-insensitive (AC3). Not stated in Jira.
- **Quantity beyond the integer range** — rejected with `400` as a malformed body, with no stock change. Quantities from 11 up to the integer maximum are handled by the cap (AC27), not here.
- **Backend unavailable from the UI** — error state, not stale data (AC25).
- **Stock changed between the UI view and the submit** — the backend decides with current stock; the UI shows the `409` message and refreshes (AC24, AC23 path).
- **Concurrent reservation for the same job** — each request is evaluated against current stock; no reservation exceeds stock (AC14).
- **Interaction with Feature 1 rules** — no change to the travel buffer, the overlap check or the technician calendar (AC16, AC26).

## Dependencies
- **Feature 1 job booking (`POST /api/jobs`, `Job` model, `JobStatus.SCHEDULED`)** — reuses the existing `Job` model and its `id` and `status` to identify and check the job for reservation. The reservation does not write to the job. Per `pipeline/decisions/feature-1-decisions.md`.
- **Feature 1 `TRAVEL_BUFFER_MINUTES = 45` and the interval overlap rule in `TechnicianAvailabilityService`** — read-only context. This feature does not use them, because reservations are not time-based (Assumption A7). Per `.github/rules/time-range-conflict-checks.md` any future time-window check must use the interval rule and the buffer.
- **MockDataStore startup seeding** — the parts seed follows the same pattern as the technician and job seed. Parts are held in the same in-memory store (no database).
- **ApiError body** — all error responses use the existing `ApiError` shape with a `message` field, the same as Feature 1.
- **Not a dependency: Technician availability calendar** — reservations do not check technician calendars. Not a dependency: the parts catalog (CRUD is out of scope).

## Metrics
- **Stock invariant** — for each part, Quantity Available plus Quantity Reserved equals the seeded total after any sequence of requests; a tester checks this after the concurrency test (AC14, AC6, AC7).
- **Over-reservation count** — the number of reservations that would push Quantity Available below zero; must be 0 in the concurrency test (AC14).
- **Test coverage of listed scenarios** — each acceptance criterion maps to at least one backend unit test or frontend component/integration test.
- **Feature 1 regression** — the existing Feature 1 test suite passes unchanged (AC26).
- **Response shape stability** — error responses carry an `ApiError` body with a non-empty `message` (all error ACs).

## Handoff
(per .github/rules/phase-handoff-contract.md)

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock Check and Job Parts Reservation |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent |
| **Inputs read** | pipeline/features/feature-2-stocks-parts-reservation.md (revised), pipeline/adr/feature-2-design-review.md (N1-N3), pipeline/approvals/feature-2-approvals.md, pipeline/features/feature-1-technician-availability.md, pipeline/decisions/feature-1-decisions.md, .github/rules/*.md, Jira EPMINAI-6308, backend Job / JobStatus / JobController / TechnicianAvailabilityService / MockDataStore / ApiError |
| **Date** | 2026-12-14 |

**Verdict:** READY

**Open questions for a human:**
- Q1: Confirm assumption A1 — only `SCHEDULED` jobs are reservable. Should a job whose start time has already passed still accept reservations?
- Q2: Confirm assumption A2 — reserving the same part again for the same job adds to the quantity (current draft) rather than replacing it.
- Q3: Confirm assumption A4 — no cancel or release of reservations in this feature. Is a release endpoint needed now?
- Q4: Confirm assumption A5 (status codes) and A6 (endpoint paths `GET /api/parts`, `GET /api/parts/{partId}/stock`, `POST /api/jobs/{jobId}/parts-reservations`).
- Q5: Confirm assumption A3 — Quantity Available is units free to reserve; Quantity Reserved is units held by reservations.
- Q6 is decided, not open: a maximum of 10 units per part per reservation line, recorded in spec A10. Lines above 10 return `409` with an `ApiError` body and no stock change (AC27).

**Blocking findings:** None
