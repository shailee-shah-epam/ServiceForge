| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent |
| **Inputs read** | `pipeline/features/`, `pipeline/requirements/`, `pipeline/decisions/`, all `.github/rules/*.md`, Feature 1 API and decision logs |
| **Date** | 2026-12-09 |

# Feature 2 — Parts Stock and Job Reservations

| Field | Value |
|---|---|
| **Status** | Candidate-built / in progress |
| **One-line intent** | Let a dispatcher check in-memory part stock and atomically reserve parts for an existing scheduled job |
| **Depends on** | Feature 1 — `POST /api/jobs` establishes the existing booked-job contract, and its `TRAVEL_BUFFER_MINUTES = 45` decision records the scheduled-job time context, although stock reservation itself uses job existence rather than time-range overlap |
| **In scope** | Add a seeded `Part` mock model with `id`, `name`, `sku`, and `quantityAvailable`; provide `GET /api/parts/{partId}` for stock; add `POST /api/jobs/{jobId}/parts/reservations` to reserve one or more parts atomically against an existing booked job and decrement stock only when every requested reservation succeeds; provide `GET /api/jobs/{jobId}/parts/reservations` for the job's reservation list; ensure that repeated reservations for the same parts are idempotent |
| **Out of scope** | Low-stock alerts; releasing or restocking reservations on cancellation or reschedule; part catalog CRUD; multiple warehouses or vans; pricing and billing; partial reservations |
| **Definition of Done** | The seeded part stock can be retrieved by part id; one or more valid reservations are accepted only for an existing booked job and decrement each requested part atomically; insufficient stock, unknown parts, unknown jobs, invalid quantities, or an empty reservation list return `400` or `404` with an `ApiError` and leave stock unchanged; a job's reserved-parts list is retrievable and contains the successful reservation details |

## Artifacts this feature touches
- `backend/src/main/java/com/serviceforge/model/Part.java`
- `backend/src/main/java/com/serviceforge/model/PartReservation.java`
- `backend/src/main/java/com/serviceforge/model/ReservationBatch.java`
- `backend/src/main/java/com/serviceforge/dto/ReservePartsRequest.java`
- `backend/src/main/java/com/serviceforge/dto/ReservationLineRequest.java`
- `backend/src/main/java/com/serviceforge/dto/ReservationBatchResponse.java`
- `backend/src/main/java/com/serviceforge/dto/ReservationLineResponse.java`
- `backend/src/main/java/com/serviceforge/exception/ReservationBadRequestException.java`
- `backend/src/main/java/com/serviceforge/exception/ReservationNotFoundException.java`
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java`
- `backend/src/main/java/com/serviceforge/service/PartReservationService.java`
- `backend/src/main/java/com/serviceforge/controller/PartController.java`
- `backend/src/main/java/com/serviceforge/controller/JobController.java`
- `backend/src/main/java/com/serviceforge/controller/ApiExceptionHandler.java`

## Handoff
**Verdict:** READY
**Open questions for a human:** Confirm the assumed reservation endpoints and payload shape: `POST /api/jobs/{jobId}/parts/reservations` with `{ "reservations": [{ "partId": 1, "quantity": 2 }] }`; confirm whether duplicate part entries in one request should be rejected or combined. Repeated POST requests are confirmed idempotent. The stated assumptions are explicit and are not used to expand scope.
**Blocking findings:** None
