## Decision: Part and reservation collections live in MockDataStore

**What was decided:** Feature 2 adds a seeded `Part` map, a `reservationsByJob` collection, and a successful-request idempotency map to `MockDataStore`; it does not alter or remove existing Feature 1 jobs, technicians, or status models.

**Why it matters beyond Feature 2:** later features must treat these as in-memory, restart-reset state and read reservations atomically from the same store; no external inventory or reservation service is introduced.

**Where it lives in code:** `backend/src/main/java/com/serviceforge/data/MockDataStore.java`, `backend/src/main/java/com/serviceforge/model/Part.java`, `backend/src/main/java/com/serviceforge/model/PartReservation.java`.

## Decision: Reservation lines are duplicate-rejected and batches are atomic

**What was decided:** duplicate `partId` entries in one POST return `400`; every structural, quantity, reference, and stock check for a batch succeeds before any stock decrement or reservation append occurs.

**Why it matters beyond Feature 2:** later callers can assume a successful batch is complete and a failed batch leaves stock and reservation collections unchanged.

**Where it lives in code:** `MockDataStore.reservePartsForJob(...)` and `PartReservationService`.

## Decision: Repeated POST uses a derived canonical idempotency key

**What was decided:** the key is `jobId + sorted(partId, quantity)` line pairs; repeated identical canonical requests after success return `200` with the original batch and do not decrement stock or append duplicate lines. No successful key is recorded for a failed request.

**Why it matters beyond Feature 2:** repeated POST clients can safely retry the same job and line set, while quantity or part changes form a new reservation request.

**Where it lives in code:** `MockDataStore`'s successfulReservationsByIdempotencyKey collection and canonical reservation-key method.

## Decision: No Angular code changes for Feature 2

**What was decided:** Angular has no HTTP call, service, model, or component change in this feature. Existing frontend behavior remains unchanged.

**Why it matters beyond Feature 2:** later UI work must explicitly add a service/model when it consumes the two parts endpoints and must not depend on an existing frontend data shape.

**Where it lives in code:** no current Angular file; backend contract is under `pipeline/adr/feature-2-adr.md`.

## Implementation decision: Store exception and response mapping

**What was implemented:** `MockDataStore.reservePartsForJob(...)` owns unknown-job, structural, unknown-part, stock, canonicalization, and idempotency precedence. `PartReservationService` delegates to that single operation and maps public results to DTOs. `ApiExceptionHandler` converts store exceptions and binding failures into stable `400` or `404` `ApiError` bodies.

**Why it matters beyond Feature 2:** later endpoints must keep validation precedence and all-or-nothing behavior in the store rather than duplicating stock checks in controllers or services.

**Where it lives in code:** `MockDataStore`, `PartReservationService`, `ApiExceptionHandler`, and the reservation DTO/exception classes.

## Implementation decision: Public reservation line shape

**What was implemented:** both POST and GET expose `ReservationLineResponse` with `id`, `name`, `sku`, and `quantityReserved`; `PartReservation.partId` is mapped to `id` and is never serialized directly.

**Why it matters beyond Feature 2:** future consumers should use the public DTO shape and must not expose or depend on `partName` or internal reservation fields.

**Where it lives in code:** `ReservationLineResponse`, `ReservationBatchResponse`, and `PartReservationService`.
