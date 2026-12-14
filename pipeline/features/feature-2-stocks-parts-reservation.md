# Feature 2 — Parts Stock Check and Job Parts Reservation

| Field | Value |
|---|---|
| **Jira** | EPMINAI-6308 |
| **Status** | Requirements approved (HG-1 APPROVED 2026-12-14T13:03:55Z); design approved (HG-2 APPROVED 2026-12-14T13:39:48Z); plan pending HG-3 re-approval. |
| **One-line intent** | Let a service coordinator check parts stock and reserve parts for a job that is already booked, so the technician has the parts they need. |
| **Depends on** | Feature 1's job booking flow (`POST /api/jobs`, `201` with a `Job` whose `status` is `SCHEDULED`, per `pipeline/decisions/feature-1-decisions.md` and the `Job` model). Reservations reference a job by its `id` and never change it. Read-only dependency on the Feature 1 decisions: `TRAVEL_BUFFER_MINUTES = 45` and the interval overlap rule in `TechnicianAvailabilityService`. This feature must not alter either. |
| **In scope** | A synthetic `Part` mock model (Part ID, Name, SKU, Quantity Available, Quantity Reserved) seeded at startup; a stock-check GET endpoint; a parts list with search by name or SKU; an atomic, all-or-nothing reservation endpoint scoped to one already-booked job; quantity validation against stock and a cap of 10 units per line; over-reservation prevention under concurrent requests; a frontend Parts Inventory section (search, selected-part stock view, job-specific reservation form showing the job ID and booking details, validation and result messages, refresh after success, loading and error states); backend unit tests and frontend component/integration tests for these scenarios. |
| **Out of scope** | Low-stock alerts or notifications. Releasing or restocking parts when a job is cancelled or rescheduled. Parts catalog CRUD (create, update, delete of parts). Multi-warehouse or per-van inventory. Pricing, billing, or invoicing. Partial reservations when requested quantities exceed stock. Advanced inventory reporting or analytics. Any change to Feature 1 booking rules, the travel buffer, or the overlap check. Checking reservations against a technician's calendar or time window. Cancelling or releasing an existing reservation (see Assumption A4). |
| **Definition of Done** | 1. `GET /api/parts` returns the seeded synthetic parts with id, name, SKU, Quantity Available and Quantity Reserved. <br>2. Parts are seeded at application startup in the in-memory mock store, alongside Technicians and Jobs. <br>3. `GET /api/parts?search=<text>` returns only parts whose name or SKU contains the text, case-insensitively. <br>4. `GET /api/parts/{partId}/stock` returns the current Quantity Available and Quantity Reserved for that part. <br>5. `GET /api/parts/{partId}/stock` for an unknown part returns `404` with an `ApiError` body. <br>6. `POST /api/jobs/{jobId}/parts-reservations` for a `SCHEDULED` job with sufficient stock for every requested part returns `201` and moves the requested quantities from Quantity Available to Quantity Reserved. <br>7. A reservation request where any line asks for more than the Quantity Available of its part returns `409` with an `ApiError` body and changes no part's stock (no partial reservation). Applies to lines within the cap (1 to 10 units); a line above 10 units returns `409` with the same no-change rule (DoD 25). <br>8. A reservation request for an unknown job returns `404` with an `ApiError` body and changes no stock. Applies to lines within the cap; the job check runs before the cap check (A10), so a request with a line above 10 units also returns `404`. <br>9. A reservation request for a job whose status is not `SCHEDULED` returns `409` with an `ApiError` body and changes no stock. Applies to lines within the cap; the status check runs before the cap check (A10), so a request with a line above 10 units also returns `409`. <br>10. A reservation request with a quantity that is zero, negative, or missing returns `400` with an `ApiError` body and changes no stock. <br>11. A reservation request with an empty parts list, or with the same part ID listed twice, returns `400` with an `ApiError` body and changes no stock. <br>12. A reservation request for a `SCHEDULED` job that names an unknown part ID returns `404` with an `ApiError` body and changes no stock. Applies to lines within the cap; the part check runs before the cap check (A10), so a request with a line above 10 units also returns `404`. For a job that is not `SCHEDULED`, DoD 9 applies first. <br>13. Concurrent reservation requests for the same stock never reserve more than the stock available (verified by a parallel test). <br>14. The Parts Inventory section lists parts with name, SKU and stock availability. <br>15. The frontend search filters the list by name or SKU. <br>16. The frontend shows the stock of a selected part from the backend. <br>17. The frontend reservation form shows the job ID and booking details of the selected job. <br>18. The frontend blocks submission and shows a validation message when a requested quantity is non-positive, exceeds available stock, or exceeds 10 units (the lower of the two upper bounds applies), without sending a request. <br>19. The frontend shows a confirmation after a successful reservation and the backend error message after a failed one. <br>20. The frontend refreshes stock availability after a successful reservation. <br>21. The frontend shows a loading state while requests are in flight and an error state when a request fails. <br>22. Feature 1 behaviour is unchanged: `GET /api/technicians`, `GET /api/technicians/{id}/jobs` and `POST /api/jobs` return the same status codes and bodies, and the existing Feature 1 tests still pass. <br>23. Reservation requests do not change any job's start time, end time or status, and do not change any technician's calendar. <br>24. Backend unit tests cover stock check, search, reservation success, all-or-nothing failure, validation and concurrency. Frontend component/integration tests cover search, stock view, reservation form validation, success and error handling. <br>25. A reservation line with a quantity above 10 returns `409` with an `ApiError` body and changes no stock, when the job is `SCHEDULED` and the part exists (A10). A line of exactly 10 units is not rejected by the cap. <br>26. If applying a reservation fails part-way (a backend unit test injects a failure on a later line), every line's stock is unchanged and the response is an `ApiError` body with a `5xx` status. |

## Assumptions (to be confirmed at HG-1)

- **A1 — "Successfully booked":** a job is reservable only when its `status` is `SCHEDULED`. `COMPLETED` and `CANCELLED` jobs are not reservable.
- **A2 — Repeated reservation:** reserving a part for a job that already holds a reservation for that part adds the requested quantity to the existing reservation. Each successful request is additive; the endpoint is not idempotent.
- **A3 — Stock semantics:** Quantity Available is units free to reserve; Quantity Reserved is units held by reservations. A successful reservation moves units from Quantity Available to Quantity Reserved, so their sum per part stays constant.
- **A4 — No release:** this feature provides no endpoint to cancel or release a reservation.
- **A5 — Status codes:** `200` for reads, `201` for a created reservation, `400` for malformed input, `404` for an unknown part or job, `409` for an unreservable job, insufficient stock, or a line above the cap (A10), and a `5xx` status for an internal apply failure (DoD 26 only; this status is an assumption for HG-1 to confirm, since Jira does not state one). Same pattern as Feature 1 (`404` not found, `409` conflict) and the `ApiError` body.
- **A6 — Endpoint paths:** the paths in the Definition of Done are proposed. The ADR may refine the response bodies but not the Definition of Done checks.
- **A7 — No time checks:** reservations are tied to a job ID only. They do not check the job's time window, the travel buffer, or technician availability.
- **A8 — Single stock pool:** stock is one shared pool, not per technician or per van.
- **A9 — Atomicity:** all requested parts are checked and updated together, or none are. The concrete mechanism (for example a lock around the store) is decided in the ADR.
- **A10 — Per-line cap and check order (decided at HG-1 revision; closes Q6):** a reservation line may request at most 10 units of one part (`quantity` 1 to 10). A line above 10 returns `409` with an `ApiError` body and changes no stock. A line of exactly 10 is valid if stock allows. The cap changes no other result: it runs after the job and part checks, so it changes only the message when stock is also short. A quantity that cannot be read as an integer (for example, beyond the integer range) is a malformed body under step 1. The exact check order for `POST /api/jobs/{jobId}/parts-reservations` is below. The first failure wins, and no stock changes on any failure.
   1. Body shape, `400` `ApiError`: malformed JSON, or a quantity or part id that is not a JSON integer number; non-numeric job or part id; `parts` missing or empty; the same part id listed twice; `partId` or `quantity` missing; quantity zero or negative (DoD 10, DoD 11). A JSON string value (for example `"3"`) is rejected with 400. A fractional number (for example 2.5 or 2.0) is rejected with 400. Exponent notation is rejected with 400.
   2. Job exists, else `404` (DoD 8).
   3. Job status is `SCHEDULED`, else `409` (DoD 9).
   4. Each line's part exists, in request order, else `404` (DoD 12).
   5. Each line is at most 10 units, in request order, else `409` (DoD 25).
   6. Each line is at most Quantity Available, in request order, else `409` (DoD 7).
   7. Apply all lines, `201` (DoD 6).
- **A11 — Frontend test runner (decided at HG-2):** Karma with Jasmine, run through the Angular CLI `ng test` target. It sets test tooling only and changes no product behaviour.

## Open questions for a human

- **Q1:** Confirm A1 (only `SCHEDULED` jobs are reservable). Should a job whose start time has already passed still accept reservations?
- **Q2:** Confirm A2. Should reserving the same part again for the same job add to the quantity, or replace it?
- **Q3:** Confirm A4. Is a way to cancel or release reservations needed now, or is that a later feature?
- **Q4:** Confirm A5 (status codes) and A6 (endpoint paths).
- **Q5:** Confirm A3 (meaning of Quantity Available and Quantity Reserved).

Q6 is closed: the per-line cap of 10 units is decided in A10.

## Artifacts this feature touches

Backend, created:
- backend/src/main/java/com/serviceforge/model/Part.java
- backend/src/main/java/com/serviceforge/model/PartReservation.java
- backend/src/main/java/com/serviceforge/service/PartService.java
- backend/src/main/java/com/serviceforge/service/PartsReservationService.java
- backend/src/main/java/com/serviceforge/service/ResourceNotFoundException.java
- backend/src/main/java/com/serviceforge/service/ConflictException.java
- backend/src/main/java/com/serviceforge/service/InvalidRequestException.java
- backend/src/main/java/com/serviceforge/service/ReservationApplyException.java
- backend/src/main/java/com/serviceforge/controller/PartsController.java
- backend/src/main/java/com/serviceforge/controller/PartsReservationController.java
- backend/src/main/java/com/serviceforge/controller/PartsExceptionHandler.java
- backend/src/main/java/com/serviceforge/dto/PartResponse.java
- backend/src/main/java/com/serviceforge/dto/PartStockResponse.java
- backend/src/main/java/com/serviceforge/dto/PartReservationLineRequest.java
- backend/src/main/java/com/serviceforge/dto/PartReservationLineResponse.java
- backend/src/main/java/com/serviceforge/dto/PartsReservationRequest.java
- backend/src/main/java/com/serviceforge/dto/PartsReservationResponse.java
- backend/src/main/java/com/serviceforge/dto/StrictIntegerDeserializer.java
- backend/src/main/java/com/serviceforge/dto/StrictLongDeserializer.java

Backend, changed:
- backend/src/main/java/com/serviceforge/data/MockDataStore.java (jobs list type, parts, reservations, stock lock, seed parts)

Backend tests, created:
- backend/src/test/java/com/serviceforge/service/PartServiceTest.java
- backend/src/test/java/com/serviceforge/service/PartsReservationServiceTest.java
- backend/src/test/java/com/serviceforge/controller/PartsControllerTest.java
- backend/src/test/java/com/serviceforge/controller/PartsReservationControllerTest.java
- backend/src/test/java/com/serviceforge/controller/TechnicianControllerRegressionTest.java

Frontend, changed:
- frontend/package.json (devDependencies, test script)
- frontend/package-lock.json (regenerated by npm install)
- frontend/angular.json (test target)
- frontend/src/app/app.module.ts
- frontend/src/app/app.component.html

Frontend, created:
- frontend/karma.conf.js
- frontend/tsconfig.spec.json
- frontend/src/app/models/part.model.ts
- frontend/src/app/services/parts.service.ts
- frontend/src/app/services/parts.service.spec.ts
- frontend/src/app/parts-inventory/parts-inventory.component.ts
- frontend/src/app/parts-inventory/parts-inventory.component.html
- frontend/src/app/parts-inventory/parts-inventory.component.css
- frontend/src/app/parts-inventory/parts-inventory.component.spec.ts
- frontend/src/app/parts-inventory/parts-reservation-form.component.ts
- frontend/src/app/parts-inventory/parts-reservation-form.component.html
- frontend/src/app/parts-inventory/parts-reservation-form.component.css
- frontend/src/app/parts-inventory/parts-reservation-form.component.spec.ts

Feature 1 files not changed: TechnicianAvailabilityService, TechnicianController, JobController, and the Feature 1 model and DTOs.

## Handoff
**Verdict:** READY
**Open questions for a human:** Q1–Q5 above (they confirm A1–A9). A10 and A11 are decided, not open; Q6 is closed by A10.
**Blocking findings:** None
