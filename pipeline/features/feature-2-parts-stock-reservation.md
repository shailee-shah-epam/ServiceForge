| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 1 — Requirements |
| **Agent** | ba-agent |
| **Inputs read** | Jira EPMINAI-6308; `pipeline/features/`; `pipeline/requirements/`; `pipeline/decisions/`; `pipeline/features/feature-1-technician-availability.md`; all `.github/rules/*.md` |
| **Date** | 2026-12-10 |

# Feature 2 — Parts Stock and Job Reservations

| Field | Value |
|---|---|
| **Status** | Candidate-built / in progress |
| **One-line intent** | Let a dispatcher check in-memory part stock and atomically reserve parts for an existing successfully booked job |
| **Depends on** | `Feature 1 — POST /api/jobs` establishes the existing booked-job contract; the `TRAVEL_BUFFER_MINUTES = 45` decision in `pipeline/decisions/feature-1-decisions.md` is retained as job-scheduling context but stock reservation itself validates job existence rather than technician availability |
| **In scope** | Add a seeded `Part` mock model with `id`, `name`, `sku`, and `quantityAvailable`; provide `GET /api/parts/{partId}` for stock lookup; provide `POST /api/jobs/{jobId}/parts/reservations` to atomically reserve one or more parts against an existing booked job and decrement stock only for a successful complete reservation; provide `GET /api/jobs/{jobId}/parts/reservations` to list reservations for a job; add Angular UI and service calls that let a dispatcher check stock, submit a reservation, and view the job reservation list |
| **Out of scope** | Low-stock alerts; releasing or restocking reservations on job cancellation or reschedule; parts-catalog CRUD; multi-warehouse or per-van stock; pricing and billing; partial reservations |
| **Definition of Done** | Seeded part stock is retrievable by part id; a complete valid reservation is accepted only for an existing booked job, decrements every requested part atomically, and is visible through the job reservation endpoint; invalid, unknown, insufficient, duplicate, or partially available requests return the specified `400` or `404` `ApiError` and leave stock and reservations unchanged; the Angular UI can complete stock lookup, reservation submission, and job reservation listing through the backend APIs |

## Artifacts this feature touches
- `backend/src/main/java/com/serviceforge/model/Part.java`
- `backend/src/main/java/com/serviceforge/model/PartReservation.java`
- `backend/src/main/java/com/serviceforge/model/ReservationBatch.java`
- `backend/src/main/java/com/serviceforge/model/ReservationResult.java`
- `backend/src/main/java/com/serviceforge/dto/ReservePartsRequest.java`
- `backend/src/main/java/com/serviceforge/dto/ReservationLineRequest.java`
- `backend/src/main/java/com/serviceforge/dto/StrictIntegerDeserializer.java`
- `backend/src/main/java/com/serviceforge/data/MockDataStore.java`
- `backend/src/main/java/com/serviceforge/service/PartReservationService.java`
- `backend/src/main/java/com/serviceforge/controller/PartController.java`
- `backend/src/main/java/com/serviceforge/controller/JobController.java`
- `backend/src/main/java/com/serviceforge/config/ReservationBodyLimitFilter.java`
- `backend/src/main/java/com/serviceforge/exception/UnknownJobException.java`
- `backend/src/main/java/com/serviceforge/exception/UnknownPartException.java`
- `backend/src/main/java/com/serviceforge/exception/InvalidReservationException.java`
- `backend/src/main/java/com/serviceforge/exception/InsufficientStockException.java`
- `backend/src/main/java/com/serviceforge/exception/Feature2ExceptionHandler.java`
- `frontend/src/app/models/part.model.ts`
- `frontend/src/app/models/reservation.model.ts`
- `frontend/src/app/services/parts-reservation.service.ts`
- `frontend/src/app/parts-reservation/parts-reservation.component.ts`
- `frontend/src/app/parts-reservation/parts-reservation.component.html`
- `frontend/src/app/parts-reservation/parts-reservation.component.css`
- `frontend/src/app/app.module.ts`
- `frontend/src/app/app.component.html`
- `pipeline/requirements/feature-2-requirements.md`

## Handoff
**Verdict:** READY
**Open questions for a human:** Confirm that the assumed route `POST /api/jobs/{jobId}/parts/reservations`, payload `{ "reservations": [{ "partId": 1, "quantity": 2 }] }`, and Angular UI scope are accepted; confirm whether duplicate `partId` entries in one request are rejected or combined. Identical repeated reservations are assumed idempotent.
**Blocking findings:** None
