# Feature 2 — Architecture Decision Record

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Reservation |
| **Phase** | 2 — Design Architect |
| **Agent** | architect-agent |
| **Inputs read** | pipeline/features/feature-2-parts-reservation.md; pipeline/requirements/feature-2-requirements.md (Confirmed decisions Q1–Q7, AC1–AC17); pipeline/approvals/feature-2-approvals.md; pipeline/decisions/feature-1-decisions.md; .github/rules/*.md; .github/skills/adr-generation-skill/SKILL.md; .claude/skills/migration-safety-skill/SKILL.md (no .github copy); .claude/skills/build-code-skill/SKILL.md (no .github copy); backend/src/main/java/com/serviceforge/{data/MockDataStore, service/TechnicianAvailabilityService, controller/JobController, dto/ApiError, dto/BookJobRequest, model/Job}.java; backend/src/test/java/com/serviceforge/service/TechnicianAvailabilityServiceTest.java |
| **Date** | 2026-12-11 |
| **Feature spec** | pipeline/features/feature-2-parts-reservation.md |

## 1. Context

Feature 2 lets a dispatcher check a part's stock and reserve parts for a `SCHEDULED` job. The specific risk is oversell: two requests for the last units of a part can both read `quantityAvailable` before either decrements it. `MockDataStore` today holds jobs in a plain `ArrayList` with no synchronisation, so nothing prevents this. A multi-line request adds a second risk: line 1 decremented while line 2 is refused would leave stock wrong. The check and decrement of every line must therefore be one atomic step, and `Job` must not gain reservation state because Feature 1 responses depend on its shape.

Gate: HG-1 row `APPROVED` (2026-12-11T07:59:22Z) is newer than `REJECTED` (2026-12-11T07:56:11Z). Requirements Q1–Q7 are applied as confirmed.

## 2. Decision

### Angular UI
No change. Q6 excludes any Angular UI, service, or model change in this feature.

### Spring Boot backend

New classes, package-by-layer per the build-code conventions. Existing classes are not modified except where listed under MockDataStore.

- `model/Part`: immutable; `id` (Long), `sku` (String), `name` (String), `quantityAvailable` (int). No setters. Stock changes replace the instance in the store.
- `model/PartReservation`: immutable; exactly `reservationId` (Long), `jobId` (Long), `partId` (Long), `quantity` (int) (AC17).
- `dto/ReservePartsRequest`: `@NotEmpty List<@NotNull @Valid PartLineRequest> parts`.
- `dto/PartLineRequest`: `@NotNull Long partId`; `@NotNull @Min(1) Integer quantity`.
- `service/PartService`: `Optional<Part> findPart(Long id)`, delegating to `MockDataStore.findPart`.
- `service/PartsReservationService`: `List<PartReservation> reserve(Long jobId, List<PartLineRequest> lines)`. First rejects a repeated `partId` with `InvalidReservationException` (no store access). Then builds a `LinkedHashMap<Long, Integer>` and calls `MockDataStore.reserveParts`. The data layer does not import DTOs.
- `service/InvalidReservationException`: `extends RuntimeException`, mapped to 400.
- `controller/PartController`: `@RequestMapping("/api/parts")`, `@GetMapping("/{id}")`.
- `controller/PartsReservationController`: `@RequestMapping("/api/jobs")`, `@PostMapping("/{jobId}/parts-reservations")`.
- Unchanged: `JobController`, `TechnicianAvailabilityService`, `Job`, `JobStatus`, `BookJobRequest`, `ApiError` (reused as-is).
- Validation and error handlers are `@ExceptionHandler` methods inside the two new controllers, not `@ControllerAdvice`. This keeps `POST /api/jobs` responses unchanged (AC16, Q5).

**API contract: `GET /api/parts/{id}`**
- 200: `{"id":1,"sku":"SKU-100","name":"Test Filter","quantityAvailable":5}`.
- 404: `ApiError`, message `No part with id {id}`.
- Non-numeric `id`: 400 `ApiError` through a controller-local handler for `MethodArgumentTypeMismatchException`. Within Q5 scope; not stated in the requirements.

**API contract: `POST /api/jobs/{jobId}/parts-reservations`**
Request body: `{"parts":[{"partId":1,"quantity":2}]}`.
- 201: JSON array with one reservation per request line, in request order: `[{"reservationId":1,"jobId":1,"partId":1,"quantity":2}]`.
- 400 `ApiError`: `parts` missing, null, or empty; a null element; `partId` null; `quantity` null, below 1, or not a number (Jackson parse failure); a repeated `partId`; malformed JSON body; non-numeric `jobId`.
- 404 `ApiError`: `No job with id {jobId}`; `No part with id {partId}`.
- 409 `ApiError`: `Job {jobId} is {status}; parts can only be reserved for SCHEDULED jobs`; `Part {partId} is already reserved for job {jobId}`; `Insufficient stock for part {partId}: requested {quantity}, available {quantityAvailable}`.
- Messages contain ids and counts only, never a customer name (no-pii rule).

**Check order.** The first failing check wins. Checks 1 to 6 run before any write, so a failure changes no stock and creates no reservation.
1. Body validation and repeated `partId` (400). No store access.
2. Job exists (404).
3. Job status is `SCHEDULED` (409).
4. Every `partId` exists (404).
5. No existing reservation for (`jobId`, `partId`) for any line (409).
6. Every line's `quantity` is at most `quantityAvailable` (409).
7. Only if 1 to 6 pass: decrement every line and append every reservation, inside the same lock.

Edge cases from the requirements map as follows. Zero stock fails check 6 for any quantity of 1 or more. Exact remaining stock passes check 6 and leaves 0. A retry after success fails check 5 with 409 and does not replay the 201. Quantity has no limit other than stock (Q5). Overlapping job times are not checked, because stock is a count and not a time window.

**Requirement coverage** (each DoD item and every AC from AC1 to AC17)

| DoD | AC | Design element |
|---|---|---|
| (1) `Part` model, seeded parts | AC1, AC3 | `Part`; `MockDataStore.seed()` adds three parts |
| (2) `GET` 200 and 404 | AC1, AC2, AC3 | `PartController`; `PartService.findPart`; `MockDataStore.findPart` |
| (3) Valid reservation 201, stock reduced | AC4, AC5 | `PartsReservationController` 201; check 7 |
| (4) Insufficient stock 409, no line applied | AC6, AC7 | check 6 runs over all lines before any write |
| (5) Unknown job or part 404, no change | AC8, AC9 | checks 2 and 4 |
| (6) `COMPLETED` or `CANCELLED` 409 | AC10, AC11 | check 3 |
| (7) Invalid body 400, no change | AC12, AC13 | check 1; `@Valid` on DTOs; controller-local 400 handler |
| (8) Repeated reservation 409 | AC14 | check 5 |
| (9) Concurrency never below 0 | AC15 | one lock covers checks 2 to 7; `findPart` reads under the same lock |
| (10) Feature 1 contracts unchanged | AC16 | `Job` unchanged; no `@ControllerAdvice`; existing `MockDataStore` signatures kept |
| (11) PII-free records and logs | AC17 | `PartReservation` has four fields; messages carry ids only |

### MockDataStore

All changes are in `backend/src/main/java/com/serviceforge/data/MockDataStore.java`.

- Add `private final Object lock = new Object();`. This one monitor guards `jobs`, `parts`, `reservations`, and the reservation id counter.
- Add `private final Map<Long, Part> parts = new LinkedHashMap<>();`, `private final List<PartReservation> reservations = new ArrayList<>();`, and `private long reservationIdSequence = 1L;` (accessed only under `lock`).
- `seed()` adds three parts, with values from the AC table: `Part(1L, "SKU-100", "Test Filter", 5)`, `Part(2L, "SKU-200", "Test Valve", 0)`, `Part(3L, "SKU-300", "Test Gasket", 10)`. Technician and job seeding is unchanged.
- Existing `save`, `getJobsForTechnician`, and `getAllJobs` run inside `synchronized (lock)`. List getters return unmodifiable copies. Signatures are unchanged.
- Add `Optional<Job> findJob(Long id)`, under `lock`. Job status is read here and never written.
- Add `Optional<Part> findPart(Long id)`, under `lock`.
- Add `List<PartReservation> reserveParts(Long jobId, Map<Long, Integer> quantitiesByPartId)`. Checks 2 to 6 and the writes in check 7 run inside one `synchronized (lock)` block. It throws `IllegalArgumentException` for 404 cases and `IllegalStateException` for 409 cases, matching `JobController`'s existing mapping. Every check runs before any write, so a refused request cannot apply part of itself. Successful writes replace each affected `Part` with a new instance and append the reservations.
- `nextJobId()` is unchanged.
- Migration: additive only. No field is renamed or removed. No frontend model or service consumes `Part` or `PartReservation`.

## 3. Reason

Chosen: one `lock` in `MockDataStore` covering the whole check-and-apply for a request, and every read or write of `jobs`, `parts`, and `reservations`.

Rejected alternative: a per-part `AtomicInteger` with compare-and-set decrement. Each line could succeed on its own, but a multi-line request would then need a compensating rollback when a later line fails. During that window a concurrent `GET /api/parts/{id}` can see a decrement that is later undone, which breaks the refusal-cleanliness metric and the all-or-nothing behaviour of AC7. A single lock makes the request atomic for readers and leaves no rollback path to test.

Rejected alternative: a `reservedParts` list on `Job`. It would change the `Job` model and the `POST /api/jobs` response, which Q1 and AC16 forbid.

Why all three collections share the lock: `reserveParts` reads `jobs` while `save` writes it. Two monitors would not serialise that pair.

Why no database transaction: out of scope, and `migration-safety-skill` requires a recorded decision before any persistence is introduced.

## 4. Impact

Risk: a future `MockDataStore` method that reads or writes `jobs`, `parts`, or `reservations` without `synchronized (lock)` lets two requests read the same `quantityAvailable` and oversell. AC15 then fails only intermittently, so a single passing run proves nothing.

Falsifiable by: the AC15 test (10 concurrent single-unit requests against 5 units) failing in any run, or a review finding a store method touching these fields outside `lock`.

Handling:
- `Part` is immutable with no setter, so stock changes only through `reserveParts`.
- All access to the three collections stays in `MockDataStore`, with no public accessor that returns the raw lists.
- The plan must run AC15 for repeated rounds, not once.
- Any new stock mutator outside `reserveParts` is a design revisit trigger: it returns to Phase 2 and needs HG-2.

## Handoff
**Verdict:** READY
**Open questions for a human:** None. Fractional quantity question confirmed: disable `ACCEPT_FLOAT_AS_INT` in Jackson globally so `1.5` returns 400 as the requirements require.
**Blocking findings:** None.
