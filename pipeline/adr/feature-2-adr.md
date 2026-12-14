# Feature 2 — Architecture Decision Record

| Field | Value |
|---|---|
| **Feature spec** | pipeline/features/feature-2-stocks-parts-reservation.md |
| **Feature** | 2 — Parts Stock Check and Job Parts Reservation (EPMINAI-6308) |
| **Phase** | 2 — Design (Architecture), refine after design review cycle 3 (HG-1 revised; A10 cap returns 409) |
| **Mode** | Standalone design revision (human-requested after cycle 3 NEEDS-HUMAN; also resolves planner BLOCKED B-1 to B-3). No gate approval is recorded or implied. |
| **Agent** | architect-agent |
| **Inputs read** | pipeline/approvals/feature-2-approvals.md (HG-1 APPROVED 2026-12-14T13:03:55Z for the revised spec and requirements; HG-2 REJECTED note 12:25:49Z), pipeline/adr/feature-2-design-review.md (cycle 2 findings N1-N10 and cycle 1 items), pipeline/features/feature-2-stocks-parts-reservation.md (A10, DoD 1-26), pipeline/requirements/feature-2-requirements.md (AC1-AC29), pipeline/decisions/feature-2-decisions.md (HG-2 decisions), pipeline/decisions/feature-1-decisions.md (travel buffer constant only; not evidence of a fixed overlap defect), pipeline/features/feature-1-technician-availability.md, pipeline/bugs_finding/bug-findings.md (empty), .github/rules/time-range-conflict-checks.md, .github/rules/no-pii-in-logs-or-prompts.md, .github/rules/scope-and-design-fidelity.md, .github/rules/phase-handoff-contract.md, .github/skills/adr-generation-skill/SKILL.md, .claude/skills/migration-safety-skill/SKILL.md, .claude/skills/build-code-skill/SKILL.md, backend `TechnicianAvailabilityService`, `Job`, `JobStatus`, `Technician`, `MockDataStore`, `JobController`, `TechnicianController`, `ApiError`, `BookJobRequest`, frontend `technician.service.ts`, `job.model.ts`, `technician.model.ts`, `app.module.ts`, `app.component.html`, `environment.ts`, `package.json`, `angular.json` |
| **Date** | 2026-12-14 |

## 1. Context

The spec adds stock that several coordinators can reserve at the same time. A part with 5 units available and 10 concurrent requests for 1 unit each must yield exactly 5 successes and 5 `409` responses (AC14). Without a guard, two requests can both read `quantityAvailable = 1` and both subtract 1, so the part is promised twice and `quantityAvailable` goes negative.

The risk is wider than one part. A reservation request names several parts and is all-or-nothing (AC7). The check and the update for every line must therefore succeed or fail together. Updating part by part is not enough, because a request can fail after some parts were already changed, and a concurrent reader or another request would see that partial state.

The job check is part of the same decision. The reservation reads the job's status and writes its per-job reservation record in the same critical section as the stock change, so a job cannot be checked against one state and reserved against another. This holds under one assumption: no code outside the stock lock writes `Job.status`. `Job.setStatus` is public, but a search of `backend/src` finds no caller of it, so the guarantee is stated on that assumption and recorded in the decisions file (m3).

The mock store has no database, so the atomicity has to come from in-process locking.

## 2. Decision

### Angular UI

Add a Parts Inventory section to the existing page. Feature 1 components are not changed.

- New component `frontend/src/app/parts-inventory/parts-inventory.component.ts`, `.html`, `.css` (selector `app-parts-inventory`). It owns the search box, the parts list, the loading and error states, and the selected-part stock view. It hosts the reservation form and refreshes the list and the selected part's stock when the form emits `reserved`.
- New component `frontend/src/app/parts-inventory/parts-reservation-form.component.ts`, `.html`, `.css` (selector `app-parts-reservation-form`). Inputs: `part` (the selected `PartStock`, with `partId`, `quantityAvailable`, `quantityReserved`) and `partName`. Output: `reserved`.
  - Job selection uses existing endpoints only: `TechnicianService.getTechnicians()` fills a technician dropdown, then `TechnicianService.getJobsForTechnician(id)` fills a job dropdown. The job dropdown keeps only jobs whose `status` is `SCHEDULED` (m8), so a `409` for a non-reservable job cannot be chosen from the UI; if the technician has no scheduled job, the dropdown shows `No scheduled jobs` and submit stays disabled. No `GET /api/jobs/{id}` endpoint is added. When a job is chosen, the form shows its job ID, customer name, start time and end time (AC20). The job list fetch uses the same latest-request-wins rule as the parts search (M4).
  - The form reserves the selected part only, one line per submit. The API accepts several lines, but the UI does not offer multi-line entry (scope, per spec In scope).
  - Quantity validation (AC21, DoD 18, M1): the message appears next to the field when the value is not an integer from 1 to `max`, or is greater than `part.quantityAvailable`, where `max = min(10, part.quantityAvailable)`. The limit of 10 is the Q6 decision recorded in spec A10 and matches the step 5 check in the service (`409`); the UI never sends a line above 10. The message reads `quantity must be between 1 and {max}` when `max` is 1 or more. When `part.quantityAvailable` is 0 (N9), the form shows `No stock available for this part` instead. Submit stays disabled and the request is not sent in either case.
  - While the request is in flight the submit button is disabled and a loading label is shown (AC22).
  - On `201` the form shows a confirmation and emits `reserved` (AC23). The parent then refreshes the stock figures from `GET /api/parts/{partId}/stock`.
  - On `400`, `404` or `409` the form shows the backend `ApiError.message` verbatim (AC24).
- New service `frontend/src/app/services/parts.service.ts`, `PartsService` (`providedIn: 'root'`, `environment.apiBaseUrl`, `HttpClient`):
  - `getParts(search?: string): Observable<Part[]>` calls `GET /parts`, adding `?search=<trimmed text>` only when the trimmed text is non-empty (DoD 3, AC3, AC18).
  - `getPartStock(partId: number): Observable<PartStock>` calls `GET /parts/{partId}/stock`.
  - `reserveParts(jobId: number, request: PartsReservationRequest): Observable<PartsReservationResponse>` calls `POST /jobs/{jobId}/parts-reservations`.
- New models `frontend/src/app/models/part.model.ts`: `Part { id, name, sku, quantityAvailable, quantityReserved }`, `PartStock { partId, quantityAvailable, quantityReserved }`, `PartsReservationLine { partId, quantity }`, `PartsReservationRequest { parts: PartsReservationLine[] }`, `PartsReservationLineResult { partId, quantityAdded, quantityReservedForJob }`, `PartsReservationResponse { jobId, reservations: PartsReservationLineResult[] }`.
- Error states (AC25): when the list or stock request fails, the component shows an error message and sets the stored stock to `null`. Stale numbers are not shown as current.
- Race handling (M4): `PartsInventoryComponent` holds the search text in a `Subject` piped through `distinctUntilChanged()` and `switchMap` to `PartsService.getParts`. Each change of the trimmed text starts one request and cancels the previous one, so a late response for older text is never shown. The selected-part stock uses the same pattern: a `Subject` of part ids piped through `switchMap` to `getPartStock`. Selecting a part sets the stock view to `null` before its request starts, so numbers from the previous part are not shown. Search is not debounced: each distinct trimmed value sends one request. Errors are caught inside the inner observable, so a failed request does not end the outer stream.
- `frontend/src/app/app.module.ts`: declare `PartsInventoryComponent` and `PartsReservationFormComponent`. `HttpClientModule` and `FormsModule` are already imported; no new module.
- `frontend/src/app/app.component.html`: add `<app-parts-inventory></app-parts-inventory>` below `<app-technician-calendar>`.
- Frontend tests (B1, DoD 24; HG-2 decision: Karma and Jasmine through the Angular CLI `ng test` target): `frontend/src/app/services/parts.service.spec.ts`, `frontend/src/app/parts-inventory/parts-inventory.component.spec.ts`, `frontend/src/app/parts-inventory/parts-reservation-form.component.spec.ts`. These are frontend component and integration specs. `parts.service.spec.ts` drives `PartsService` through `HttpClientTestingModule`. The two component specs use the real `PartsService` behind `HttpClientTestingModule`, so they test the component and service together. Setup, all under `frontend/`, pinned to the installed Angular 17.3 line:
  - `package.json` devDependencies: `karma` `~6.4.0`, `karma-jasmine` `~5.1.0`, `karma-chrome-launcher` `~3.2.0`, `jasmine-core` `~5.1.0`, `@types/jasmine` `~5.1.0`. The Karma builder `@angular-devkit/build-angular:karma` already ships in `@angular-devkit/build-angular`, so no extra builder package is added. `karma-coverage` is not added because no coverage requirement exists.
  - `package.json` script: `test` set to `ng test --watch=false`.
  - `frontend/angular.json`: a `test` target with builder `@angular-devkit/build-angular:karma`, options `polyfills` `["zone.js", "zone.js/testing"]`, `tsConfig` `tsconfig.spec.json`, `karmaConfig` `karma.conf.js`, `styles` `["src/styles.css"]`, `scripts` `[]`.
  - `frontend/tsconfig.spec.json` (required by the test target): extends `./tsconfig.json`, `compilerOptions.types` `["jasmine"]`, `outDir` `./out-tsc/spec`, `include` `["src/**/*.spec.ts", "src/**/*.d.ts"]`.
  - `frontend/karma.conf.js`: `frameworks` `['jasmine']`, plugins `karma-jasmine` and `karma-chrome-launcher`, `browsers` `['ChromeHeadless']` for local runs, `singleRun` `true`, and a custom launcher `ChromeHeadlessCI` (`base: 'ChromeHeadless'`, `flags: ['--no-sandbox']`) for CI, which often runs as root on Linux. CI runs `ng test --watch=false --browsers=ChromeHeadlessCI`. Local runs need a Chrome install. `npm install` regenerates `frontend/package-lock.json` when the devDependencies are added; the regenerated lock file is committed with the change (N7).
  - Test cases (each mapped to an AC in the traceability table under Decision): `parts-inventory.component.spec.ts` covers list display and loading (AC17), search (AC18), selected-part stock (AC19), refresh after `reserved` (AC23), the error state with no stale stock (AC25), and ignoring a late response for an older search term or part (M4). `parts-reservation-form.component.spec.ts` covers the job details (AC20); validation of quantity 0, negative, 11, above stock, and no stock, with no request sent (`HttpTestingController.expectNone`, AC21, N9); submit disabled and loading in flight (AC22); confirmation and `reserved` emit on `201` (AC23); the backend `ApiError` message on `400`, `404` and `409` (AC24); and only `SCHEDULED` jobs in the job dropdown (m8). `parts.service.spec.ts` covers the request URLs, and the `search` parameter only when the trimmed text is non-empty.

### Spring Boot backend

Package layout follows AGENTS.md (model, data, service, controller, dto). Constructor injection only. `ResponseEntity<T>` on every endpoint.

**New model classes (`com.serviceforge.model`)**

- `Part`: fields `Long id`, `String name`, `String sku` (both final), `int quantityAvailable`, `int quantityReserved`. Getters for all fields. One mutator `void moveAvailableToReserved(int quantity)` that subtracts from available and adds to reserved. It is called only from `PartsReservationService` inside the stock lock. It throws `IllegalStateException` when the quantity is above `quantityAvailable` or below 1 (m4). The service checks stock first, so this guard is a backstop for other callers. The class and `moveAvailableToReserved` are public and non-final so the AC28 test can subclass them to inject a fault. A second mutator, `void undoMoveAvailableToReserved(int quantity)`, reverses one move; only the failed-apply undo in `PartsReservationService` calls it, and no endpoint does (A4).
- `PartReservation`: fields `Long jobId`, `Long partId` (both final), `int quantity`. Getters, and `void addQuantity(int quantity)`. One record per (job, part) pair. Repeated reservations add to it (A2).

**New exception classes (`com.serviceforge.service`)** — used only by the new services and controllers:

- `ResourceNotFoundException extends RuntimeException` → HTTP `404`.
- `ConflictException extends RuntimeException` → HTTP `409`.
- `InvalidRequestException extends RuntimeException` → HTTP `400`.
- `ReservationApplyException extends RuntimeException` → HTTP `500`, thrown only when a stock move fails during apply (see the Apply phase paragraph).

Feature 1 keeps `IllegalArgumentException` and `IllegalStateException`, and `JobController` is not changed.

**New service classes (`com.serviceforge.service`)**

- `PartService` (constructor takes `MockDataStore`):
  - `List<PartResponse> getParts(String search)`: under the stock lock, copies each part to a `PartResponse`. A null or blank trimmed search returns all parts. Otherwise it keeps parts whose name or SKU contains the trimmed text, compared with `toLowerCase(Locale.ROOT)` on both sides. The result follows seed order.
  - `PartStockResponse getPartStock(Long partId)`: under the stock lock, returns the snapshot. Throws `ResourceNotFoundException("No part with id " + partId)` when the part is unknown.
- `PartsReservationService` (constructor takes `MockDataStore`):
  - `PartsReservationResponse reserve(Long jobId, PartsReservationRequest request)`. Validation order is fixed below and matches spec A10, which closes Q6 (HG-1 APPROVED 2026-12-14T13:03:55Z). Steps 2 to 7 run inside `dataStore.inStockLock(...)`; step 1 runs before the lock.

**New DTOs (`com.serviceforge.dto`)**

- `PartResponse`: `id`, `name`, `sku`, `quantityAvailable`, `quantityReserved`.
- `PartStockResponse`: `partId`, `quantityAvailable`, `quantityReserved`.
- `PartsReservationRequest`: `@NotEmpty(message = "must contain at least one entry") @Valid List<PartReservationLineRequest> parts`.
- `PartReservationLineRequest`: `@JsonDeserialize(using = StrictLongDeserializer.class)` `@NotNull(message = "is required") Long partId`, `@JsonDeserialize(using = StrictIntegerDeserializer.class)` `@NotNull(message = "is required") @Min(value = 1, message = "must be at least 1") Integer quantity`. There is no upper bound here: the 10-unit cap is step 5 of the service and returns `409` (A10, Q6). `Integer`, not `int`, so a missing quantity is detected as `null`. Messages are set on the annotations (m7), so the 400 text is exactly the wording in the validation order below.
- **Strict integer binding (B-1, standalone; revised at HG-3).** `quantity` and `partId` carry `@JsonDeserialize` with the two classes `StrictIntegerDeserializer` and `StrictLongDeserializer` in `dto`, on these two fields only. Each accepts only a JSON number token that is an integer literal (no decimal point, no exponent) within its type's range. A JSON string of any kind fails binding, including `"3"`. Any other non-null value fails binding with `InvalidFormatException`: `2.5`, `2.0` (rejected because it has a decimal point, even though its value is whole), `1e2` (rejected because of the exponent), `"3"`, `"abc"`, and out-of-range integers; Spring reports it as `HttpMessageNotReadableException`, which the handler maps to `400` `ApiError` `request body is malformed`. A JSON `null` skips the deserializer, so `@NotNull` reports `is required`. Chosen over: `JsonNode` fields (the type checks would move out of Bean Validation into each controller); a global `ObjectMapper` or `DeserializationFeature` change (changes Feature 1 binding and breaks AC26); `@JsonFormat(shape = STRING)` (its effect on `2.5` for an `Integer` field is not established without running it).
- `PartsReservationResponse`: `jobId`, `List<PartReservationLineResponse> reservations`.
- `PartReservationLineResponse`: `partId`, `quantityAdded`, `quantityReservedForJob` (the job's total for that part after this request).

**New controllers (`com.serviceforge.controller`)**

- `PartsController`, `@RequestMapping("/api/parts")`:
  - `GET ""` with optional `@RequestParam(required = false) String search` → `200` with `List<PartResponse>`.
  - `GET "/{partId}/stock"` → `200` with `PartStockResponse`, or `404` through the handler.
- `PartsReservationController`, `@RequestMapping("/api/jobs")`:
  - `POST "/{jobId}/parts-reservations"` with `@Valid @RequestBody PartsReservationRequest` → `201` with `PartsReservationResponse`.
- `PartsExceptionHandler`, `@RestControllerAdvice(assignableTypes = {PartsController.class, PartsReservationController.class})`. The `assignableTypes` scope keeps the `POST /api/jobs` response for Feature 1 exactly as it is today.
  - `ResourceNotFoundException` → `404` `ApiError(e.getMessage())`.
  - `ConflictException` → `409` `ApiError(e.getMessage())`.
  - `InvalidRequestException` → `400` `ApiError(e.getMessage())`.
  - `ReservationApplyException` → `500` `ApiError("parts reservation could not be applied; no stock was changed")`.
  - `MethodArgumentNotValidException` → `400` `ApiError` with one field error as `{field} {message}`, for example `parts[0].quantity must be at least 1`. Bean Validation gives no error order, so tests use one invalid field per case.
  - `HttpMessageNotReadableException` (malformed JSON, or a `quantity` or `partId` that the strict deserializers reject, including fractional values and out-of-range values) → `400` `request body is malformed`.
  - `MethodArgumentTypeMismatchException` (non-numeric `jobId` or `partId`) → `400` `jobId must be a number` / `partId must be a number`.

**Validation order for `POST /api/jobs/{jobId}/parts-reservations`** (first failure wins; no stock changes on any failure):

1. Body shape and duplicates → `400`, checked before any lookup (spec A10, step 1). Binding and Bean Validation in `PartsReservationController` cover malformed JSON, a `quantity` outside the `int` range or a `partId` outside the `long` range, a `quantity` or `partId` that is not a JSON integer literal (a string, `2.5`, `2.0` or `1e2`; rejected by the strict deserializers during binding, see Strict integer binding), non-numeric path ids (`jobId must be a number`, `partId must be a number`), `parts` missing or empty (`parts must contain at least one entry`), `partId` missing (`parts[i].partId is required`), `quantity` missing (`parts[i].quantity is required`), and `quantity` less than 1 (`parts[i].quantity must be at least 1`). The duplicate check runs first in `PartsReservationService.reserve`, in request order, before the lock: `part {partId} is listed more than once`. There is no upper bound in this step: a quantity above 10 passes (A10, Q6). Bean Validation gives no error order, so each test sets one invalid field.
2. Job exists, else `404` `No job with id {jobId}` (DoD 8).
3. Job status is `SCHEDULED`, else `409` (DoD 9).
4. Each line's part exists, in request order, else `404` `No part with id {partId}` (DoD 12). DoD 12 and AC13 are checked for `SCHEDULED` jobs; a job that is not `SCHEDULED` returns `409` at step 3 first (N8).
5. Each line is at most 10 units, in request order, else `409` `Line for part {partId} requests {quantity} units; the limit is 10 per line` (DoD 25, A10). The cap runs before the stock check, so a line above 10 returns `409` by the cap even when stock would also fail (AC27).
6. Each line is at most Quantity Available, in request order, else `409` `Insufficient stock for part {partId}: requested {requested}, available {available}`. The first failing line is named. Nothing is changed. Each line's new `quantityAvailable`, new `quantityReserved` and the job's new total for that part are computed here into a plan, before any mutation (M2).
7. Apply, `201` on success (DoD 6). Runs inside the lock in two parts. 7a: move each planned line with `part.moveAvailableToReserved(quantity)`, in request order. If a move throws, reverse every move already made with `part.undoMoveAvailableToReserved(quantity)`, in reverse order, and throw `ReservationApplyException`, which returns `500` (AC28, DoD 26). 7b: only after all moves succeed, add each planned quantity to the `PartReservation` for (jobId, partId), creating it if needed. The `201` body is built from the planned totals, not from the mutated objects.

Step 1 touches no shared state and runs before the lock is taken; steps 2 to 7 run inside the lock. Body errors (step 1) take precedence over the job and part lookups (steps 2 and 4), so DoD 8 and DoD 12 apply to requests with a valid body (m2).

**Apply phase and rollback (M2, N3).** Step 7a runs inside the lock. It moves each planned line in request order. If a move throws, it reverses the moves already made, in reverse order, with `undoMoveAvailableToReserved`, and throws `ReservationApplyException`. Step 7b writes the `PartReservation` records only after every move succeeded, so a failed apply records no reservation. Infallibility of steps 1 to 6 is a design property: (a) step 1 rejects duplicate part ids, so each part appears in at most one line, and every line is checked against stock that no earlier line changed; (b) step 5 bounds each line to 10 units and step 6 checks `quantity <= quantityAvailable` under the same lock, so the `IllegalStateException` guard in `Part.moveAvailableToReserved` (m4) cannot fire; (c) the per-job totals are computed in step 6 with `Math.addExact`, and step 7b only assigns them. The rollback is the second layer that keeps AC7 and DoD 7 true if that property ever fails. Its verification is AC28 (DoD 26), test `applyFailureOnLaterLineRollsBackEarlierLines`, which injects the failure on a later line.

**API contract**

| Method and path | Request | Success | Error statuses and bodies |
|---|---|---|---|
| `GET /api/parts` | optional query `search` | `200` `[{"id":1,"name":"Brake Pad Set","sku":"SF-BRK-001","quantityAvailable":10,"quantityReserved":0}]`; empty array when nothing matches | none expected |
| `GET /api/parts/{partId}/stock` | path `partId` | `200` `{"partId":1,"quantityAvailable":10,"quantityReserved":0}` | `400` `ApiError` (non-numeric id); `404` `{"message":"No part with id {partId}"}` |
| `POST /api/jobs/{jobId}/parts-reservations` | `{"parts":[{"partId":1,"quantity":3}]}` | `201` `{"jobId":1,"reservations":[{"partId":1,"quantityAdded":3,"quantityReservedForJob":5}]}` | `400` `ApiError` (step 1: malformed JSON, a `partId` or `quantity` that is a string, decimal (`2.5`, `2.0`) or exponent (`1e2`), empty or missing `parts`, duplicate part, missing or non-positive value); `404` `ApiError` (steps 2 and 4); `409` `ApiError` (steps 3, 5 and 6); `500` `ApiError` (step 7a apply failure; stock rolled back) |

Every error body is `{"message": "..."}` (`ApiError`). No error message includes a customer name, email or phone number. Messages use only ids, statuses and quantities (no PII, per `.github/rules/no-pii-in-logs-or-prompts.md`).

**Seed data (`MockDataStore.seed()`)**, added after the existing technicians and jobs:

- Part 1: "Brake Pad Set", SKU `SF-BRK-001`, available 10, reserved 0.
- Part 2: "Oil Filter", SKU `SF-OIL-002`, available 5, reserved 0.
- Part 3: "Spark Plug", SKU `SF-SPK-003`, available 20, reserved 0.

All values are synthetic. Technicians and jobs are seeded exactly as in Feature 1.

**Concurrency and locking**

- `MockDataStore` owns `private final Object stockLock`, and exposes only `public <T> T inStockLock(Supplier<T> action)`, which runs `action` inside `synchronized (stockLock)`. The monitor is never returned, so callers outside `MockDataStore` cannot hold it (m5).
- All reads of parts (`PartService`) and all writes to parts and reservations (`PartsReservationService`) run inside `dataStore.inStockLock(...)`. Readers never observe a half-applied reservation.
- The lock is a single store-wide monitor, not one per part.

**Jobs collection thread safety.** `MockDataStore.jobs` changes from `ArrayList` to `CopyOnWriteArrayList`. Reservations read jobs inside the stock lock, but Feature 1's `bookJob` adds jobs outside it. An `ArrayList` could throw `ConcurrentModificationException` during the reservation's job lookup. This is a data-layer change only. No behaviour, status code or body changes.

**New `MockDataStore` methods**

- `List<Part> getAllParts()` (unmodifiable view), `Optional<Part> findPart(Long id)`, `void addPart(Part part)` (used by `seed()` and by tests).
- `Optional<Job> findJob(Long id)`.
- `Optional<PartReservation> findReservation(Long jobId, Long partId)`, `void addReservation(PartReservation reservation)`.
- `<T> T inStockLock(Supplier<T> action)`. This replaces `getStockLock()`, so the monitor is not visible outside `MockDataStore` (m5).

Existing methods (`getAllTechnicians`, `findTechnician`, `getJobsForTechnician`, `getAllJobs`, `save`, `nextJobId`) are unchanged.

**Backend tests** (DoD 24, under `backend/src/test/java/com/serviceforge/`; the AC-to-test table is in the next section):

- `service/PartServiceTest`: `seedsThreePartsAtStartup` (AC2), `searchMatchesNameOrSkuCaseInsensitively` (AC3), `blankSearchReturnsAllParts`, `unknownPartStockThrowsNotFound` (AC5).
- `service/PartsReservationServiceTest`: a fresh store per test (`@BeforeEach`: `dataStore = new MockDataStore(); dataStore.seed();`, because `@PostConstruct` does not run on `new`). Cases: `reservesAllLinesWhenStockAllows` (AC6), `insufficientLineLeavesAllPartsUnchanged` (AC7: first line valid, second short, both parts unchanged), `unknownJobThrowsNotFound` (AC8), `completedAndCancelledJobsAreConflict` (AC9), `duplicatePartIdIsRejectedBeforeLookups` (AC12), `unknownPartThrowsNotFound` (AC13), `tenConcurrentRequestsForFiveUnitsReserveExactlyFive` (AC14), `repeatReservationIsAdditive` (AC15), `jobFieldsUnchangedAfterReservation` (AC16), `lineAboveCapIsConflictBeforeStock` (AC27), `exactlyTenUnitsAgainstTenAvailableSucceeds` (AC29), `lineAboveCapWithUnknownJobReturns404` (DoD 8 with a line above 10), `lineAboveCapWithCompletedJobIsConflict` (DoD 9 and DoD 25; B-3), `applyFailureOnLaterLineRollsBackEarlierLines` (AC28; the test adds a `FailingPart`, a `Part` subclass whose `moveAvailableToReserved` throws, as the second line's part through `addPart`, and the first line's part is a normal `Part`), and `createdTotalsEqualStoredTotals` (the `201` totals equal the stored totals after apply, M2). The stock invariant (Available + Reserved equals the seeded total) is asserted after each case.
  - AC14 setup (M3, N5): the part is `Test Part` (id 4, SKU `SF-TST-004`, 5 available, 0 reserved), added with `dataStore.addPart(...)`, so the test does not depend on seed values. Ten `SCHEDULED` jobs for technician 3 (no seeded jobs) are created with `dataStore.save(new Job(dataStore.nextJobId(), 3L, ...))` with distinct start times, bypassing `TechnicianAvailabilityService.bookJob`, because the Feature 1 overlap and travel-buffer rules are not under test here. A fixed pool of 10 threads: each thread counts down a ready latch and waits on a start latch (`CountDownLatch(1)`), so all 10 requests are released together. Assertions: exactly 5 `201`, exactly 5 `ConflictException`, and the part ends with `quantityAvailable` 0 and `quantityReserved` 5.
- `controller/PartsReservationControllerTest` (`@WebMvcTest(controllers = {PartsReservationController.class, JobController.class})`, `@MockBean PartsReservationService` and `@MockBean TechnicianAvailabilityService`). Each HTTP case asserts the status and the `ApiError` body. Stock effects are asserted at service level.
  - Success: `validReservationReturns201WithBody` (AC6, DoD 6): `201`, and the body totals `quantityAdded` and `quantityReservedForJob` for each line.
  - Not found and conflict: `unknownJobReturns404ApiError` (AC8); `completedJobReturns409ApiError` (AC9); `unknownPartReturns404ApiError` (AC13); `stockAndCapReturn409ApiError` (AC7 and AC27, two cases: a short line rejected by stock, and a line of 11 units rejected by the cap). The mocked service throws `ConflictException` with the matching message.
  - Validation: `duplicatePartReturns400ApiError` (AC12); `zeroNegativeOrMissingQuantityReturns400` (AC10); `emptyPartsListReturns400` (AC11); `fractionalQuantityReturns400` (B-1, HG-3; one case each for `2.5`, `2.0`, `1e2` and the JSON string `"3"` on `quantity`) and `fractionalPartIdReturns400` (the same four values on `partId`), each asserting `400` and an `ApiError` body; `stringQuantityReturns400` (HG-3; JSON string `"3"` on `quantity`, the string rule's own case), `400` and `ApiError`; malformed JSON, `400` `ApiError`.
  - Apply failure: `applyFailureReturns500ApiError` (AC28).
  - `postJobsStillReturnsFeature1Statuses` (AC26): `POST /api/jobs` returns `201` for a valid booking, `409` for an overlap and `404` for an unknown technician, with the mocked `bookJob`.
- `controller/PartsControllerTest` (`@WebMvcTest(controllers = PartsController.class)`, `@MockBean PartService`): `getPartsReturns200WithSeededParts` (AC1), `getPartStockReturns200WithBody` (AC4), `unknownPartStockReturns404ApiError` (AC5).
- Feature 1 regression (DoD 22): the existing `backend/src/test/java/com/serviceforge/service/TechnicianAvailabilityServiceTest.java` runs unchanged and must pass. That run is the DoD 22 evidence, together with `controller/TechnicianControllerRegressionTest` (B-2): `@WebMvcTest(controllers = TechnicianController.class)` with `@MockBean TechnicianAvailabilityService`, case `getTechniciansAndJobsKeepFeature1Statuses`. `GET /api/technicians` returns `200` and a JSON array; `GET /api/technicians/{id}/jobs` returns `200` and a JSON array for a known id, and `404` with an `ApiError` body for an unknown id.

### Test traceability (AC1-AC29)

Backend cases are `Class.method` names in `backend/src/test/java/com/serviceforge/`. Frontend cases are spec file and case name under `frontend/src/app/`.

| AC | Test |
|---|---|
| AC1 | `controller/PartsControllerTest.getPartsReturns200WithSeededParts` |
| AC2 | `service/PartServiceTest.seedsThreePartsAtStartup` |
| AC3 | `service/PartServiceTest.searchMatchesNameOrSkuCaseInsensitively` |
| AC4 | `controller/PartsControllerTest.getPartStockReturns200WithBody` |
| AC5 | `controller/PartsControllerTest.unknownPartStockReturns404ApiError`; `service/PartServiceTest.unknownPartStockThrowsNotFound` |
| AC6 | `service/PartsReservationServiceTest.reservesAllLinesWhenStockAllows`; `controller/PartsReservationControllerTest.validReservationReturns201WithBody` |
| AC7 | `service/PartsReservationServiceTest.insufficientLineLeavesAllPartsUnchanged`; `controller/PartsReservationControllerTest.stockAndCapReturn409ApiError` (stock case) |
| AC8 | `service/PartsReservationServiceTest.unknownJobThrowsNotFound`; `controller/PartsReservationControllerTest.unknownJobReturns404ApiError` |
| AC9 | `service/PartsReservationServiceTest.completedAndCancelledJobsAreConflict`; `controller/PartsReservationControllerTest.completedJobReturns409ApiError` |
| AC10 (and spec A10 step 1, B-1, HG-3) | `controller/PartsReservationControllerTest.zeroNegativeOrMissingQuantityReturns400`; `controller/PartsReservationControllerTest.fractionalQuantityReturns400`; `controller/PartsReservationControllerTest.fractionalPartIdReturns400`; `controller/PartsReservationControllerTest.stringQuantityReturns400` |
| AC11 | `controller/PartsReservationControllerTest.emptyPartsListReturns400` |
| AC12 | `service/PartsReservationServiceTest.duplicatePartIdIsRejectedBeforeLookups`; `controller/PartsReservationControllerTest.duplicatePartReturns400ApiError` |
| AC13 | `service/PartsReservationServiceTest.unknownPartThrowsNotFound`; `controller/PartsReservationControllerTest.unknownPartReturns404ApiError` |
| AC14 | `service/PartsReservationServiceTest.tenConcurrentRequestsForFiveUnitsReserveExactlyFive` |
| AC15 | `service/PartsReservationServiceTest.repeatReservationIsAdditive` |
| AC16 | `service/PartsReservationServiceTest.jobFieldsUnchangedAfterReservation` |
| AC17 | `parts-inventory/parts-inventory.component.spec.ts`: `lists name, SKU and availability and shows loading` |
| AC18 | `parts-inventory/parts-inventory.component.spec.ts`: `filters by name or SKU`; `ignores a late response for an older search term` |
| AC19 | `parts-inventory/parts-inventory.component.spec.ts`: `fetches and shows the stock of the selected part` |
| AC20 | `parts-inventory/parts-reservation-form.component.spec.ts`: `shows job ID, customer, start and end` |
| AC21 | `parts-inventory/parts-reservation-form.component.spec.ts`: `blocks quantity 0, negative, 11 and above stock without a request`; `shows no-stock message when quantityAvailable is 0` |
| AC22 | `parts-inventory/parts-reservation-form.component.spec.ts`: `disables submit and shows loading while in flight` |
| AC23 | `parts-inventory/parts-reservation-form.component.spec.ts`: `shows confirmation and emits reserved on 201`; `parts-inventory/parts-inventory.component.spec.ts`: `refreshes stock after reserved` |
| AC24 | `parts-inventory/parts-reservation-form.component.spec.ts`: `shows the ApiError message for 400, 404 and 409` |
| AC25 | `parts-inventory/parts-inventory.component.spec.ts`: `shows error state and clears stock on failure` |
| AC26 | `controller/PartsReservationControllerTest.postJobsStillReturnsFeature1Statuses` |
| AC27 | `service/PartsReservationServiceTest.lineAboveCapIsConflictBeforeStock`; `controller/PartsReservationControllerTest.stockAndCapReturn409ApiError` (cap case) |
| AC28 | `service/PartsReservationServiceTest.applyFailureOnLaterLineRollsBackEarlierLines`; `controller/PartsReservationControllerTest.applyFailureReturns500ApiError` |
| AC29 | `service/PartsReservationServiceTest.exactlyTenUnitsAgainstTenAvailableSucceeds` |
| DoD 22 (Feature 1 regression) | `service/TechnicianAvailabilityServiceTest` (existing class, run unchanged) |
| DoD 22 (GET endpoints, B-2) | `controller/TechnicianControllerRegressionTest.getTechniciansAndJobsKeepFeature1Statuses` |
| DoD 9 and DoD 25 (B-3) | `service/PartsReservationServiceTest.lineAboveCapWithCompletedJobIsConflict` |

### MockDataStore

Changes, concretely:

- New fields: `private final List<Part> parts = new CopyOnWriteArrayList<>();`, `private final List<PartReservation> reservations = new CopyOnWriteArrayList<>();`, `private final Object stockLock = new Object();`.
- `jobs` changes from `ArrayList` to `CopyOnWriteArrayList` (see Concurrency and locking).
- `seed()` adds the three parts through `addPart`.
- The methods listed under Spring Boot backend are added.
- Model shapes are unchanged: `Technician`, `Job` and `JobStatus` keep their fields and types. Migration safety (`.claude/skills/migration-safety-skill/SKILL.md`): the change is additive, every existing seeded record is kept, and no consumer of `Job` or `Technician` changes.

### Feature 1 (no change)

`TechnicianAvailabilityService` (including `TRAVEL_BUFFER_MINUTES = 45` and the interval overlap rule), `TechnicianController`, `JobController` and `POST /api/jobs` keep their code, status codes and bodies (A7, AC26). Reservations do not read or write the travel buffer, the technician calendar or any time window. `MockDataStore` is the one Feature 1 artifact this feature changes (the `jobs` list type and new methods); see the MockDataStore section below. Feature 1 behaviour is unchanged by those changes. The Feature 1 overlap defect (`bookJob` compares exact start times) is not fixed here; it is tracked in the Feature 1 backlog (HG-2, m6).

## 3. Reason

**Chosen: one store-wide `synchronized` monitor (`stockLock`) around the check and the update of the whole request.** It makes the all-or-nothing rule trivially true: the check of every line and the update of every line happen inside one critical section, so no thread sees a partial result. It also covers the job status read and the per-job reservation write in the same step, on the assumption in Context (m3) that nothing outside the lock writes `Job.status`.

**Rejected 1: per-part locks (`synchronized` or `AtomicInteger` compare-and-set on each part).** A request names several parts, so it needs several locks. Taken in request order, two requests naming the same two parts in opposite order can deadlock. Sorting by part id avoids that, but it adds an ordering rule that every future caller must follow. Compare-and-set per part also cannot undo a partial reservation without a compensating step, and during that compensation other readers and reservations see stock that was reserved and then released. That breaks AC7 and the stock invariant under concurrency.

**Rejected 2: a database transaction with row locking.** It gives the same atomicity with less code, but AGENTS.md and the build-code-skill forbid a database without a recorded decision, and the spec puts persistence out of scope. The in-process lock is the only atomic option that fits the no-database rule.

## 4. Impact

Falsifiable risk: the `stockLock` guarantee holds only while the backend runs as a single JVM. If two backend instances serve the same mock store (for example, two processes behind a load balancer, each with its own `MockDataStore`), both can read the same `quantityAvailable` and each can reserve it, so the stock invariant (Available + Reserved constant per part) breaks and over-reservation can occur. Handling: this repo runs one `mvn spring-boot:run` instance (AGENTS.md, "How to run it"); the design does not claim cross-instance safety. Trigger for revisiting: any change that runs more than one backend instance, adds a shared store, or introduces a database must record a new decision in `pipeline/decisions/` before that change ships. The concurrency test (AC14) detects in-process over-reservation only.

Authorization assumption (M5, stated, not a second risk): the mock store has no authentication, matching Feature 1. Any caller that can reach the backend can read stock and reserve parts. No authentication is added without a recorded decision in `pipeline/decisions/feature-2-decisions.md`.

## Changes since review cycle 1

| ID | Status | Change |
|---|---|---|
| B1 | Addressed | Frontend tests: Karma and Jasmine per HG-2. Added devDependencies, `test` script, `test` target, `tsconfig.spec.json`, `karma.conf.js` and the named spec files (Frontend tests section). |
| M1 | Superseded by cycle 2 (N1) | Cap is 10 units per line, returns `409` at step 5 after the job and part checks (spec A10, HG-1 APPROVED 13:03:55Z). Frontend limit is `min(10, quantityAvailable)`. |
| M2 | Superseded by cycle 2 (N3) | Plan computed before any mutation (step 6). Apply has a rollback (step 7a) and a test that injects a failure on a later line (AC28). The earlier no-test rationale is removed. |
| M3 | Addressed | AC14 setup stated: direct `dataStore.save` with reason, ready and start latches, assertions 5 x `201`, 5 x `409`, Available 0, Reserved 5. |
| M4 | Addressed | `switchMap` latest-request-wins for the search and the selected-part stock; stock view cleared on selection; search not debounced. |
| M5 | Addressed | Authorization assumption in Impact; recorded in the decisions file. |
| m1 | Addressed | Feature 1 (no change) section cross-references MockDataStore; Feature 1 behaviour unchanged. |
| m2 | Addressed | Body errors (steps 1 and 2) take precedence over lookups; DoD 8 applies to valid-body requests. |
| m3 | Addressed | Context states the job-status guarantee assumes no writer outside the lock; recorded in the decisions file. |
| m4 | Addressed | `moveAvailableToReserved` throws `IllegalStateException` when the quantity is above `quantityAvailable` or below 1. |
| m5 | Addressed | `getStockLock()` replaced by `inStockLock(Supplier)`; the monitor is not exposed. |
| m6 | Addressed | Feature 1 decisions file no longer cited as evidence of fixed behaviour; the overlap defect is in the Feature 1 backlog. No Feature 1 code change. |
| m7 | Addressed | Messages set on the Jakarta annotations; tests assert exact text. |
| m8 | Addressed | Job dropdown shows only `SCHEDULED` jobs (filter in the component). |

### Changes since review cycle 2

| ID | Status | Change |
|---|---|---|
| N1 | Addressed | Validation order matches spec A10: step 1 `400` without the cap; steps 2 to 4 job and part checks; step 5 cap `409`; step 6 stock `409`. The `@Max(10)` annotation is removed. |
| N2 | Addressed | ADR cites spec A10 and requirements AC27 to AC29 as the approved source of Q6 (HG-1 APPROVED 13:03:55Z). |
| N3 | Addressed | Step 7a rollback on a failed move, `ReservationApplyException` `500`, and AC28 test `applyFailureOnLaterLineRollsBackEarlierLines`. Infallibility is restated as a design property. |
| N4 | Addressed | AC-to-test traceability table covers AC1 to AC29. |
| N5 | Addressed | AC14 setup names `Test Part` (5 available) added with `addPart`, and a fresh `MockDataStore` in `@BeforeEach`. |
| N6 | Addressed | `PartsReservationControllerTest` names its `@MockBean` set and `controllers` attribute; `postJobsStillReturnsFeature1Statuses` covers AC26; one invalid field per case. |
| N7 | Addressed | `npm install` regenerates and commits `frontend/package-lock.json`; `ChromeHeadlessCI` launcher with `--no-sandbox`. |
| N8 | Addressed | DoD 12 and AC13 are checked for `SCHEDULED` jobs; step 3 (`409`) runs first for other statuses (A10). |
| N9 | Addressed | `No stock available for this part` when `quantityAvailable` is 0. |
| N10 | Addressed | Cap and Karma/Jasmine are cited to the HG-2 REJECTED note (12:25:49Z) and the HG-1 APPROVED note (13:03:55Z). The `APPROVED` HG-2 entry said the value was pending. |

No finding is disputed.

### Changes since review cycle 3 (standalone)

| ID | Status | Change |
|---|---|---|
| F1 | Addressed | Named HTTP cases added to `PartsReservationControllerTest` (`validReservationReturns201WithBody`, `unknownJobReturns404ApiError`, `completedJobReturns409ApiError`, `duplicatePartReturns400ApiError`, `unknownPartReturns404ApiError`, `stockAndCapReturn409ApiError`). Traceability rows AC6, AC7, AC8, AC9, AC12, AC13 and AC27 name them. Service-level tests kept. |
| F2 | Addressed | Existing `TechnicianAvailabilityServiceTest` run named as DoD 22 evidence, in the test section and a traceability row. |
| F3 | Addressed in decisions file | Stock invariant wording updated in `pipeline/decisions/feature-2-decisions.md`: reservations use `moveAvailableToReserved`; `undoMoveAvailableToReserved` only on rollback. The ADR already states this. |
| F4 | Addressed | Review-process parenthetical removed from the `frontend/tsconfig.spec.json` bullet. |
| F5 | Addressed | Spec status line is outside the architect role and was not edited. Owner: ba-agent or the human. |

### Changes since planner BLOCKED (standalone)

| ID | Status | Change |
|---|---|---|
| B-1 | Addressed (standalone) | Non-integer `quantity` and `partId` return `400` `ApiError` through two field-level deserializers on `PartReservationLineRequest` only (Strict integer binding). Validation-order step 1 and the API contract row updated. Tests `fractionalQuantityReturns400` and `fractionalPartIdReturns400` added. Global `ObjectMapper` unchanged. |
| B-2 | Addressed (standalone) | `controller/TechnicianControllerRegressionTest.getTechniciansAndJobsKeepFeature1Statuses` added and mapped to DoD 22. |
| B-3 | Addressed (standalone) | `service/PartsReservationServiceTest.lineAboveCapWithCompletedJobIsConflict` added and mapped to DoD 9 and DoD 25. |
| N-1 | Not changed (standalone) | AC16 endpoint read-back not added. The B-2 test is a WebMvc test with a mocked service, so it cannot read real job state. `jobFieldsUnchangedAfterReservation` remains the AC16 evidence. |

### Changes since HG-3 rejection (standalone)

| ID | Status | Change |
|---|---|---|
| HG3-1 | Addressed (standalone) | Strict binding is JSON integer literals only. A JSON string, `2.5`, `2.0` or `1e2` fails binding for `quantity` and `partId`. The string rule (`-?[0-9]+`) is removed. Binding paragraph, validation-order step 1 and the API contract 400 row updated. |
| HG3-2 | Addressed (standalone) | Tests: `fractionalQuantityReturns400` and `fractionalPartIdReturns400` cover `2.5`, `2.0`, `1e2` and `"3"`; `stringQuantityReturns400` added. Traceability row AC10 updated. |
| HG3-3 | Addressed in decisions file (standalone) | `pipeline/decisions/feature-2-decisions.md` entry "reservation request integers are strict" states the same rule. |

## Handoff
**Verdict (standalone):** READY
**Open questions for a human:** None blocking. Q6 is closed by spec A10 (10 units per line, `409` after job and part checks). The frontend tests need a local Chrome install for `ChromeHeadless`; CI uses `ChromeHeadlessCI`.
**Blocking findings:** None
