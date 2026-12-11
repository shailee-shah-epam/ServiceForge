# Feature 2 — Decision Log

## Decision: reservations are separate in-memory records linked by jobId

**What was decided:** a reservation is a `PartReservation` (`reservationId`, `jobId`, `partId`, `quantity`) held in `MockDataStore`. The `Job` model is not changed.

**Why it matters beyond Feature 2:** later features (release, cancel, listing) must find reservations in the store by `jobId`. They must not expect fields on `Job`.

**Where it lives in code:** `backend/src/main/java/com/serviceforge/model/PartReservation.java`; `MockDataStore` `reservations` list.

## Decision: one lock guards stock, jobs, and reservations

**What was decided:** a single `lock` object in `MockDataStore` guards the job list, the part map, the reservation list, and the reservation id counter. The stock check and decrement for every line of a request run in one `synchronized` block.

**Why it matters beyond Feature 2:** any new store method touching these collections must take the same lock. A method that skips it can oversell stock under concurrency.

**Where it lives in code:** `MockDataStore.lock`, `MockDataStore.reserveParts(...)`.

## Decision: parts-endpoint error mapping is controller-local

**What was decided:** `IllegalArgumentException` maps to 404, `IllegalStateException` to 409, and `InvalidReservationException` to 400, all with `ApiError` bodies. Handlers live in `PartsReservationController` and `PartController`. There is no `@ControllerAdvice`.

**Why it matters beyond Feature 2:** a global handler would change the `POST /api/jobs` 400 body, which the Feature 1 contract fixes (AC16, requirements Q5).

**Where it lives in code:** `controller/PartsReservationController.java`, `controller/PartController.java`.
