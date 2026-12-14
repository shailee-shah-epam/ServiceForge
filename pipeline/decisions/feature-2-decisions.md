# Feature 2 — Decision Log

Decisions made in the Feature 2 design (EPMINAI-6308) that later features may need to retrieve. Full reasoning is in `pipeline/adr/feature-2-adr.md`.

## Decision: reservations are serialised by one store-wide lock

**What:** every parts read and every parts reservation runs inside `dataStore.inStockLock(...)`, which runs its action inside `synchronized` on one `Object` owned by `MockDataStore`. A reservation request's check of every line and its update of every line happen in one critical section.

**Why it matters:** this is the only mechanism that makes the all-or-nothing rule (AC7) and the no-over-reservation rule (AC14) hold together in the in-memory store. Per-part locks can deadlock or leave partial state visible to other readers. A database transaction is out of scope under the no-database rule.

**Limit:** the guarantee holds for one backend JVM only. Running a second backend instance against its own `MockDataStore` breaks it. Any change that runs more than one instance must record a new decision before it ships.

**Where it lives:** `backend/src/main/java/com/serviceforge/data/MockDataStore.java` (`stockLock`, `inStockLock(...)`); `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` and `PartService.java` (calls to `inStockLock`).

## Decision: stock invariant per part

**What:** for each part, `quantityAvailable + quantityReserved` equals the seeded total and never changes. A reservation moves units from available to reserved and never creates or removes units. `quantityAvailable` is never below zero.

**Why it matters:** this is the metric the tester checks after the concurrency test (AC14). Any change that adds or removes units (restock, release, cancel) breaks the invariant and needs a new decision. Release is out of scope (A4).

**Where it lives:** `backend/src/main/java/com/serviceforge/model/Part.java` (reservations use `moveAvailableToReserved(int)`; `undoMoveAvailableToReserved(int)` is used only on rollback); the invariant is asserted in `backend/src/test/java/com/serviceforge/service/PartsReservationServiceTest.java`.

## Decision: reservations are additive per job and part

**What:** a `PartReservation` is keyed by (jobId, partId). A repeated successful request for the same pair adds to the existing quantity (A2). The endpoint is not idempotent.

**Why it matters:** a retried request reserves again. Clients must not retry `201` responses blindly.

**Where it lives:** `backend/src/main/java/com/serviceforge/model/PartReservation.java`; `PartsReservationService.reserve(...)`.

## Decision: failed apply rolls back and returns 5xx

**What:** if a stock move fails during apply (step 7a), the service reverses the moves already made in reverse order, records no reservation, and throws `ReservationApplyException`, which returns `500` with an `ApiError` body. No `201` is returned and no stock changes. The `5xx` status is an assumption presented at HG-1 (A5, DoD 26, AC28).

**Why it matters:** the all-or-nothing rule (AC7, DoD 7) must hold even if the infallibility of steps 1 to 6 is broken by a later change. The rollback is the second layer; the test `applyFailureOnLaterLineRollsBackEarlierLines` (AC28) verifies it. The `500` is a new status for this feature; clients must treat it as a retryable server error and must not assume a reservation happened.

**Where it lives:** `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` (step 7a); `backend/src/main/java/com/serviceforge/model/Part.java` (`undoMoveAvailableToReserved`); `backend/src/main/java/com/serviceforge/service/ReservationApplyException.java`; `PartsExceptionHandler`.

## Decision: reservations never touch job or calendar data

**What:** `POST /api/jobs/{jobId}/parts-reservations` reads the job's `id` and `status` only. It does not write the job, check its time window, apply `TRAVEL_BUFFER_MINUTES`, or read the technician calendar (A7).

**Why it matters:** Feature 1's `TRAVEL_BUFFER_MINUTES = 45` and the interval overlap rule in `TechnicianAvailabilityService` stay as they are. Any future check that compares a reservation with a time window must use the interval rule in `.github/rules/time-range-conflict-checks.md`.

**Where it lives:** `backend/src/main/java/com/serviceforge/service/PartsReservationService.java`.

## Decision: jobs collection is thread-safe for reads under the lock

**What:** `MockDataStore.jobs` changes from `ArrayList` to `CopyOnWriteArrayList`. Feature 1's `bookJob` writes outside the stock lock, so reservations can read jobs while a booking adds one.

**Why it matters:** prevents `ConcurrentModificationException` during a reservation's job lookup. Feature 1 behaviour is unchanged.

**Where it lives:** `backend/src/main/java/com/serviceforge/data/MockDataStore.java`.

## Decision: reservation-lock visibility is limited to MockDataStore

**What:** `MockDataStore` exposes only `<T> T inStockLock(Supplier<T> action)`. The monitor object is private and is not returned, so no caller outside `MockDataStore` can hold it.

**Why it matters:** an external `synchronized` on the monitor would block all reservations and reads. Keeping the monitor private means the lock is used only by the code that needs it.

**Where it lives:** `backend/src/main/java/com/serviceforge/data/MockDataStore.java` (`inStockLock`).

## Decision: job status is assumed to have no writer outside the stock lock

**What:** the reservation's job status read and its per-job reservation write are atomic only if no code outside `inStockLock` changes `Job.status`. `Job.setStatus` is public, and a search of `backend/src` finds no caller. Feature 2 relies on that assumption and does not guard `setStatus`.

**Why it matters:** a future status change (for example a cancel endpoint) that bypasses the lock would let a job be checked against one status and reserved against another, and the guarantee would fail silently. Any new status writer must take `inStockLock` or record a new decision.

**Where it lives:** `backend/src/main/java/com/serviceforge/model/Job.java` (`setStatus`); `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` (job status check).

## Decision: no authentication; any caller can reserve parts

**What:** the mock store has no authentication, matching Feature 1. `GET /api/parts`, `GET /api/parts/{partId}/stock` and `POST /api/jobs/{jobId}/parts-reservations` accept any caller. No authentication or authorization is added in Feature 2.

**Why it matters:** a stock-changing endpoint without caller checks is a deliberate mock-scope limit, not an oversight. Adding authentication needs its own recorded decision before the feature ships outside the mock environment.

**Where it lives:** `pipeline/adr/feature-2-adr.md` (Impact, authorization assumption); the endpoint controllers under `backend/src/main/java/com/serviceforge/controller/`.

## Decision: frontend tests use Karma and Jasmine

**What:** the frontend test runner is Karma with Jasmine, run through the Angular CLI `ng test` target. Source: HG-2 decision recorded in the REJECTED note (2026-12-14T12:25:49Z) and carried into spec A11; the earlier HG-2 APPROVED entry (12:23:49Z) left the runner pending. CI uses a `ChromeHeadlessCI` launcher with `--no-sandbox`.

**Why it matters:** the frontend had no test target, so DoD 24's component and integration specs could not run. This adds a new dependency and must be installed and configured in the frontend before those specs run.

**Where it lives:** `frontend/package.json` (devDependencies, test script), `frontend/angular.json` (`test` target), `frontend/karma.conf.js`.

## Decision: maximum 10 units per reservation line, returns 409

**What:** a reservation line with a `quantity` above 10 returns `409` with an `ApiError` body and changes no stock. The check runs after the job and part checks and before the stock check, so a line above 10 returns `404` for an unknown job or part, `409` for a non-`SCHEDULED` job, and `409` by the cap rather than by stock (spec A10, DoD 25, AC27). A line of exactly 10 is valid if stock allows (AC29). The value 10 was recorded at HG-2 (REJECTED note, 2026-12-14T12:25:49Z); the cap order and the `409` status are recorded in the HG-1 APPROVED revision (2026-12-14T13:03:55Z). Closes Q6.

**Why it matters:** the status is part of the API contract. Frontend validation must keep the limit at `min(10, quantityAvailable)` so that the UI never sends a line above 10. The cap is not a `400`; DoD 10 covers only zero, negative or missing quantity.

**Where it lives:** `backend/src/main/java/com/serviceforge/service/PartsReservationService.java` (step 5 cap check); the frontend reservation form validation (`parts-reservation-form.component.ts`).

## Decision: reservation request integers are strict

**What:** `quantity` and `partId` in the reservation request accept only a JSON integer literal (no decimal point, no exponent) within the field's range. A JSON string of any kind (for example `"3"`) fails binding. A decimal (`2.5`, `2.0`), an exponent (`1e2`) or a string returns `400` `ApiError`. The rule is set by field-level deserializers on `PartReservationLineRequest` only. (HG-3, standalone.)

**Why it matters:** Jackson's default accepts `2.5` as `2` for `Integer` and `Long`, which would reserve fewer units than requested (spec A10 step 1). A global `ObjectMapper` change would alter Feature 1 binding and break AC26, so no other DTO or endpoint uses this rule. `2.0` is rejected on purpose: it has a decimal point, so it is not an integer literal, even though its value is whole.

**Where it lives:** `backend/src/main/java/com/serviceforge/dto/PartReservationLineRequest.java` (field annotations); `backend/src/main/java/com/serviceforge/dto/StrictIntegerDeserializer.java`; `backend/src/main/java/com/serviceforge/dto/StrictLongDeserializer.java`. Tests: `PartsReservationControllerTest.fractionalQuantityReturns400`, `fractionalPartIdReturns400` and `stringQuantityReturns400`.

## Decision: Feature 1 overlap defect is tracked in the Feature 1 backlog

**What:** `TechnicianAvailabilityService.bookJob` still compares exact start times. The Feature 1 decisions file wrongly says the defect is fixed. Feature 2 does not change this rule. Routed to the Feature 1 backlog at HG-2.

**Why it matters:** a reader of the decisions file would assume the defect is closed. Feature 2 must not cite that file as evidence of fixed behaviour.

**Where it lives:** `backend/src/main/java/com/serviceforge/service/TechnicianAvailabilityService.java` (`bookJob`, line with `existing.getStartTime().equals(startTime)`).

## Decision: human-confirmed deviations for feature 2 (EPMINAI-6308)

- **Karma framework entry (confirmed by human).** frontend/karma.conf.js lists '@angular-devkit/build-angular' in frameworks in addition to 'jasmine'. The plan's frameworks: ['jasmine'] alone loads zero specs with this builder (Angular 17.3). The config also sets a local Chrome fallback in CHROME_BIN when unset; CI keeps its own binary.
- **AC10 scope for strict-integer rules (confirmed by human).** The string, decimal, exponent, boolean and out-of-range quantity rules are covered by named tests (fractionalQuantityReturns400, fractionalPartIdReturns400, stringQuantityReturns400, nonIntegerOrOutOfRangeQuantityReturns400) and are referenced to AC10. No new acceptance criterion is added.
- **Working-tree hygiene for the PR (confirmed by human).** Unrelated files (.github/agents/, pipeline/memory/, root package-lock.json, .idea/, frontend/out-tsc/, __pycache__) are excluded from the feature commit.
- **HG-4 cycle (human decision).** HG-4 was rejected to fix finding F-01 (a JSON null element in parts must return 400 ApiError, not 500). The human approved MINOR findings F-03 to F-09 as known items, deferred and not fixed in this cycle. The Karma default browser is the local ChromeHeadless browser; CI selects ChromeHeadlessCI with --browsers.
- **Angular Karma plugin line (F-02, human decision: keep).** frontend/karma.conf.js keeps require('@angular-devkit/build-angular/plugins/karma'). Without it, the 'framework:@angular-devkit/build-angular' entry has no provider and Karma fails to start (verified). Kept as a deviation from the plan's Karma text; Karma and Jasmine remain the approved runner (HG-2).
