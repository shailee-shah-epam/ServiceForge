# Feature 2 — Parts Reservation

| Field | Value |
|---|---|
| **Status** | Candidate-built / in progress |
| **One-line intent** | Let a dispatcher check a part's stock and reserve parts for a job that has already been booked. |
| **Depends on** | Feature 1 `POST /api/jobs` flow and its jobs in `MockDataStore`: a reservation requires an existing job with status `SCHEDULED`. Feature 2 does not depend on overlap detection or the 45-minute travel buffer (`pipeline/decisions/feature-1-decisions.md`), and does not read or change `TRAVEL_BUFFER_MINUTES`. The Feature 1 decision-record mismatch (overlap logged as fixed, not in code) is non-blocking here; correcting that record is a separate human-owned action (Handoff, F1). |
| **In scope** | (1) A `Part` mock model with `id`, `sku`, `name`, and `quantityAvailable`, seeded at startup in `MockDataStore` like `Technician` and `Job`. (2) `GET /api/parts/{id}` to check a part's stock. (3) Reserving one or more parts for a job with status `SCHEDULED`, all-or-nothing, through `POST /api/jobs/{jobId}/parts-reservations`. A reservation is a separate in-memory record linked to the job by `jobId`; the `Job` model is unchanged (requirements Q1). (4) Serialising the check-and-decrement of `quantityAvailable` in the in-memory store, including the thread-safety of `MockDataStore` only as needed for AC15 (requirements Q7). |
| **Out of scope** | Low-stock alerts; releasing or restocking reservations on job cancel or reschedule; parts-catalog CRUD (create, update, delete of parts); multi-warehouse or per-van stock; pricing and billing; partial reservations (a request either reserves every line or none); listing or deleting reservations; changes to `Job`, `JobStatus`, or the `POST /api/jobs` response; fixing the Feature 1 overlap defect or applying the travel buffer in `bookJob(...)` (Feature 2 does not depend on either); correcting the Feature 1 decision record (separate human-owned action); changing the Feature 1 `@Valid` non-`ApiError` 400 body on `POST /api/jobs` (confirmed by requirements Q5); Angular UI changes (requirements Q6); any database or persistence. |
| **Definition of Done** | (1) `Part` model exists and at least three synthetic parts, one with `quantityAvailable` = 0, are seeded at startup. (2) `GET /api/parts/{id}` returns 200 with `id`, `sku`, `name`, `quantityAvailable`; an unknown id returns 404 with an `ApiError` body. (3) A valid `POST /api/jobs/{jobId}/parts-reservations` for a `SCHEDULED` job with sufficient stock returns 201 and reduces each part's `quantityAvailable` by exactly the requested quantity. (4) A line whose quantity exceeds `quantityAvailable` returns 409 with an `ApiError` body, and no line in that request changes stock or creates a reservation. (5) An unknown `jobId` or `partId` returns 404 with an `ApiError` body and changes no stock. (6) A job whose status is `COMPLETED` or `CANCELLED` returns 409 with an `ApiError` body and changes no stock. (7) A body with an empty or missing `parts` list, a null or quantity below 1, or a duplicate `partId` returns 400 with an `ApiError` body and changes no stock. (8) A second reservation for the same job and part returns 409 with an `ApiError` body and changes no stock. (9) Concurrent reservation requests never drive `quantityAvailable` below 0. (10) `POST /api/jobs` and `GET /api/technicians/{id}/jobs` response shapes and the Feature 1 test suite are unchanged. (11) Reservation records contain only `reservationId`, `jobId`, `partId`, and `quantity`; no customer name or other PII, and logs reference ids only. |

## Artifacts this feature touches

### Phase 5 — Implementation (2026-12-11)

New files:
- `backend/src/main/java/com/serviceforge/model/Part.java`
- `backend/src/main/java/com/serviceforge/model/PartReservation.java`
- `backend/src/main/java/com/serviceforge/dto/PartLineRequest.java`
- `backend/src/main/java/com/serviceforge/dto/ReservePartsRequest.java`
- `backend/src/main/java/com/serviceforge/service/InvalidReservationException.java`
- `backend/src/main/java/com/serviceforge/service/PartService.java`
- `backend/src/main/java/com/serviceforge/service/PartsReservationService.java`
- `backend/src/main/java/com/serviceforge/controller/PartController.java`
- `backend/src/main/java/com/serviceforge/controller/PartsReservationController.java`
- `backend/src/main/java/com/serviceforge/config/JacksonConfig.java`

Modified files:
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java` — added single `lock`, immutable parts and reservations state, `findPart`, `findJob`, synchronized wrappers on existing `save`, `getJobsForTechnician`, `getAllJobs`, `nextJobId`, and new `reserveParts` implementing checks 2-7 atomically.

No frontend changes (Q6 confirmed).

Tests are not part of Phase 5 — they are added by `tester-agent` in Phase 6.

## Handoff
**Verdict:** READY
**Open questions for a human:** None outstanding; Q1-Q7 confirmed under HG-1 rejection note (see `pipeline/requirements/feature-2-requirements.md`, Confirmed decisions).
**Blocking findings:** None.
