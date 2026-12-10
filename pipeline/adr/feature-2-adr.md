| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 2 — Design Architect |
| **Agent** | architect-agent |
| **Inputs read** | `pipeline/features/feature-2-parts-stock-reservation.md`; `pipeline/requirements/feature-2-requirements.md`; `pipeline/decisions/feature-1-decisions.md`; `pipeline/approvals/feature-2-approvals.md`; existing backend/frontend code; `.github/rules/*.md` |
| **Date** | 2026-12-10 |

# Feature 2 — Architecture Decision Record

| Field | Value |
|---|---|
| **Feature spec** | pipeline/features/feature-2-parts-stock-reservation.md |
| **Review cycle** | Rework cycle 1 after HG-2 REJECTED |
| **Jira** | EPMINAI-6308 |

## 1. Context

Feature 2 adds mutable parts, reservation batches, and three REST operations to the in-memory platform. The design must atomically validate and allocate all lines, preserve exact successful retries even after stock reaches zero or is depleted by another job, expose consistent snapshots to readers, and map every invalid or malformed request to `ApiError`. It must also cover concurrent booking and reservation access without changing Feature 1's scheduling semantics.

The Feature 2 models and synchronization are in scope as a mock-only data-model/concurrency change. They require explicit HG-2 approval; HG-2 was previously REJECTED and this revision addresses review findings DR2-001 through DR2-004 before any implementation or planning proceeds.

## 2. Decision

### Angular UI

Add `Part` and reservation TypeScript interfaces under `frontend/src/app/models/`, and add `PartsReservationService` under `frontend/src/app/services/`. The service is the only HTTP layer and uses `environment.apiBaseUrl`:

- `getPart(partId: number): Observable<Part>` calls `GET /api/parts/{partId}`.
- `reserveParts(jobId: number, request: ReservePartsRequest): Observable<ReservationBatch>` calls `POST /api/jobs/{jobId}/parts/reservations`.
- `getJobReservations(jobId: number): Observable<ReservationLine[]>` calls `GET /api/jobs/{jobId}/parts/reservations`.

Add `PartsReservationComponent` under `frontend/src/app/parts-reservation/`, register it in `AppModule`, and mount it from `AppComponent`. The component owns only job id, part id, quantity, the stock lookup result, reservation lines, success text, and error text. It delegates all HTTP operations to `PartsReservationService`; it contains no stock, validation, or reservation business logic.

The UI sends `{ "reservations": [{ "partId": 1, "quantity": 2 }] }` with duplicate `partId` values left as separate entered lines. It never combines duplicates. Known-part lookup displays `name`, `sku`, and `quantityAvailable`. A first POST success displays success and refreshes stock for every requested part plus the job reservation list. A retry may return the original batch and receives the same refresh behavior. Every `400` or `404` response reads only `error.message`, displays a clear non-PII message, performs no optimistic mutation, and leaves existing successful UI state unchanged. Other unclassified HTTP failures display the safe generic message `Unable to process the request` and do not imply state changed.

### Spring Boot backend

Add package-by-layer types: `Part`, `PartReservation`, and `ReservationBatch` under `model`; `ReservePartsRequest` and `ReservationLineRequest` under `dto`; `PartController`, job reservation routes in `JobController`, and `PartReservationService` under `service`/`controller`. `ApiError` remains `{ "message": "..." }` and is the sole Feature 2 error body. Every endpoint returns `ResponseEntity<T>`.

**GET stock contract**

- `GET /api/parts/{partId}`
- Success `200 OK`: `{"id":1,"name":"Synthetic Brake Pad","sku":"SBP-001","quantityAvailable":12}`.
- Invalid/non-numeric path id: `400`, `ApiError { "message": "partId must be a positive integer" }`.
- Unknown part: `404`, `ApiError { "message": "No part with id {partId}" }`.

**POST reservation contract**

- `POST /api/jobs/{jobId}/parts/reservations`
- First success `201 CREATED`: `ReservationBatch` containing `id`, `jobId`, and reservation lines.
- Identical retry `200 OK`: the original `ReservationBatch`, unchanged stock, and no additional batch or line.
- Invalid/non-numeric job id: `400`, `ApiError { "message": "jobId must be a positive integer" }`.
- Unknown job: `404`, `ApiError { "message": "No job with id {jobId}" }`.
- Unknown part: `404`, `ApiError { "message": "No part with id {partId}" }`.
- Invalid request, duplicate part, insufficient stock, or integer limit violation: `400` with the exact stable message listed below.

Stable messages:

- Missing body or missing/non-array `reservations`: `"Reservations must contain at least one line"`.
- Null reservation element: `"Reservation line must not be null"`.
- Missing/null `partId`: `"Reservation partId is required"`.
- Missing/null `quantity`: `"Reservation quantity is required"`.
- Non-positive quantity: `"Reservation quantity must be greater than zero for part id {partId}"`.
- Duplicate part id: `"Duplicate part id {partId} in reservation request"`.
- Insufficient stock: `"Insufficient stock for part id {partId}: requested {quantity}, available {available}"`.
- Quantity outside an implementation integer limit: `"Reservation quantity must be an integer between 1 and 2147483647"`.
- Malformed JSON or unreadable body: `"Malformed JSON request"`.
- Unknown fields may be ignored only by existing Jackson defaults; no extra fields are admitted into the model or response, and they do not create state.

The response batch id is created once for the initial success. A line contains only `partId`, `name`, `sku`, and `quantity`. `ReservationBatch` contains `id`, `jobId`, and `reservations`; it is not mutable by HTTP callers.

**GET job reservations contract**

- `GET /api/jobs/{jobId}/parts/reservations`
- Known job with reservations: `200 OK` with the reservation-line array.
- Known job with no reservations: `200 OK` with `[]`.
- Unknown job: `404`, `ApiError { "message": "No job with id {jobId}" }`.
- Invalid/non-numeric job id: `400`, `ApiError { "message": "jobId must be a positive integer" }`.

**Canonical idempotency and locked sequence**

`MockDataStore.reservePartsAtomically(Long jobId, List<ReservationLineRequest> lines)` is the sole Feature 2 stock and reservation mutation. It is `synchronized` and executes this exact order:

1. Validate the job id, reject null/empty lines, null elements, missing/invalid quantities, missing/invalid part ids, duplicate part ids, and integer overflow limits. Structural validation makes no state changes.
2. Verify the job exists. This is a resource lookup, not stock availability; unknown job returns `404` before mutation.
3. Verify every requested part exists. Unknown parts return `404` before mutation. Every lookup is under the same store lock.
4. Compute the canonical idempotency key from `jobId + sorted (partId, quantity)` pairs. Array order does not affect the key. `ReservationLineRequest` values are copied before key calculation and mutation.
5. Search the successful-batch collection for that exact key **before** any availability check for a new allocation. If found, return a defensive copy of the original batch with `200` semantics; return no new allocation and perform no stock mutation.
6. Only if no successful batch is found, perform every `quantity <= quantityAvailable` check. Reject the entire request with `400 Insufficient stock` at the first deterministic insufficient part; no stock or reservation writes occur.
7. After every check passes, decrement all part quantities and add one `ReservationBatch` with one immutable line per requested part in one critical section. The batch and each line are stored from copied values, and the caller receives a defensive copy.

A changed quantity, changed distinct part set, or the same canonical lines for another job has a different key and is not an exact retry. Duplicate part ids are rejected before key lookup. Failed requests are never cached as successful batches. The exact-stock boundary succeeds; a later identical retry first finds the successful batch and succeeds even though stock is zero or another job depleted stock.

**Read/write consistency**

Make all methods that read or mutate `parts`, `reservationBatches`, `jobs`, or reservation-batch state synchronized on `MockDataStore`. In particular, `save(Job)`, `findJob`, `getAllJobs`, `findPart`, `getAllParts`, `getReservationsForJob`, and `reservePartsAtomically` use the same intrinsic monitor. This serializes stock writes and reservation writes with job booking and Feature 2 reads in the single mock process.

Stock snapshots, job snapshots, and reservation arrays are copied before leaving the store lock. Read methods never expose backing `ArrayList` elements or mutable reservation objects. `getReservationsForJob` verifies the job under the lock, then returns immutable-value copies. `findPart` and `findJob` expose existing models only after copying them as needed; no Feature 2 read mutates a backing collection. Concurrent reader behavior is therefore: readers either see the pre-allocation state or the complete post-allocation state, never an intermediate line or partial stock decrement. This also makes “book job, then reserve” visible to a reservation submitted after the booking method returns.

**Error ownership**

Use custom `UnknownJobException`, `UnknownPartException`, `InvalidReservationException`, and `InsufficientStockException` (or equivalent non-PII domain exceptions) converted by a REST exception handler. The handler for Feature 2 assigns `404` to unknown job/part and `400` to invalid/insufficient input. No stack trace, exception class name, internal collection name, or request payload is returned.

Add a scoped `@RestControllerAdvice(assignableTypes = { PartController.class, JobController.class })` or package-specific advice for Spring deserialization and binding failures:

- `HttpMessageNotReadableException`/empty or unreadable body: `400` with `"Malformed JSON request"` or `"Reservations must contain at least one line"` as applicable; never a framework body.
- `MethodArgumentTypeMismatchException` for path ids: `400` with `"jobId must be a positive integer"` or `"partId must be a positive integer"`.
- `MethodArgumentNotValidException` and `ConstraintViolationException`: `400` with a stable Feature 2 `ApiError` message; no bean-validation default body.
- Null elements are rejected explicitly in the store validation because validation annotations do not reliably protect nested null elements.
- Missing request body and missing/empty/null `reservations` use the stable `400` messages above.

Existing Feature 1 `POST /api/jobs` behavior must remain unchanged: its local `IllegalArgumentException -> 404` and `IllegalStateException -> 409` handling remains authoritative, and no global exception mapping may reinterpret it. Feature 1 regressions test that existing booking status and scheduling behavior remain intact.

### MockDataStore

Add additive collections and types:

- `List<Part> parts`, `List<ReservationBatch> reservationBatches`, and a reservation batch id sequence.
- Seed only synthetic data: part 1 `Synthetic Brake Pad / SBP-001 / 12`, part 2 `Synthetic Oil Filter / SOF-002 / 8`, and part 3 `Synthetic Spark Plug / SSP-003 / 20`.
- Add `findJob`, `findPart`, `getAllParts`, `getReservationsForJob`, and `reservePartsAtomically` while preserving all existing `Technician`, `Job`, `JobStatus`, job seed, and `AtomicLong jobIdSequence` behavior.
- Keep no successful reservations seeded; all parts and batches reset on restart.
- Store reservation batch lines as immutable value copies. The existing `Job.status` remains unchanged and stock reservation validates job existence only; it performs no overlap, availability, or travel-buffer logic.

This is an additive model change, not a database migration. Existing backend and Angular model/service consumers are inventoried and Feature 1 seed and API tests are retained. The change is reversible because removing Feature 2 types/collections does not require renaming or removing existing `Job`, `Technician`, or job-sequence fields.

### Security and privacy checkpoint

- **OWASP/authorization assumptions:** This training/mock application has no authentication or authorization contract. The design adds no auth library, role model, claims, or security gate and does not invent one. For this feature, the existing local application trust boundary is assumed; the implementation must not claim an authenticated dispatcher. Any future endpoint access policy requires an explicit security decision and gate, not an implied Feature 2 authorization rule.
- **Input validation:** Validate positive job/part ids and reservation quantities, reject null lines/fields, duplicates, empty lists, malformed JSON, and path type mismatch before mutation. Treat unknown resources separately from malformed input.
- **Integer/overflow limits:** Use positive `int` quantities and `Integer.MAX_VALUE` as the maximum quantity. Perform all stock comparisons and remaining-balance calculations using `long` or guarded `int` subtraction to avoid overflow. A batch cannot contain duplicate ids, and the in-memory catalog bounds distinct valid part ids, preventing an unbounded list of distinct lines.
- **PII/secrets:** Synthetic fixture names and SKUs only. Never log request bodies, user text, exception payloads, API keys, or customer values. Logs use only `jobId`, `partId`, and resource outcome; no PII or secrets are introduced.
- **DoS/large batches:** Reject malformed and oversized request bodies through the HTTP framework and reject any batch with more distinct lines than the catalog can supply (catalog entries are finite; duplicates are already rejected). No multi-megabyte DTO or unbounded collection accumulation is retained outside the request lifetime. Detailed framework limits remain deployment configuration, not application state.
- **Mock-store integrity:** The store is the sole mutation authority; no controller or Angular code mutates stock or reservation backing collections. Synchronized read/write methods and defensive copies prevent oversubscription and partial snapshot publication. A later shared/persistent deployment requires replacement of this local lock with an explicit transaction/row/distributed-lock decision.

## 3. Reason

The store-level synchronized operation is chosen over controller/service check-then-act and service-only locking because both can race or allow an API caller to mutate stock outside the invariant. A real database with transactional locking is rejected: JPA/persistence is forbidden by the approved mock-only convention and would require an explicit dependency and data-model decision. The store lock is stronger for this process and preserves existing service contracts.

A stored canonical batch key is chosen over a caller-supplied idempotency header because the requirements promise exact payload retries and do not approve a new header. Sorting distinct `(partId, quantity)` pairs makes reorder a same logical request. The successful-batch lookup precedes availability specifically to make exact-stock and concurrent-identical retries succeed.

Rejecting duplicate `partId` entries is chosen over combining quantities because AC6/Edge-case requirements require duplicate rejection; combining would silently change request semantics and create ambiguous key semantics.

## 4. Impact

Exactly one risk: if the application is later deployed across multiple JVMs or the mock store is replaced by shared/persistent state, the intrinsic synchronized store monitor will no longer serialize mutations across processes and stock may be oversubscribed; handling requires an explicit shared transaction/row-lock or distributed-lock decision and a new ADR approval before such a deployment is enabled.

## Handoff

**Verdict:** READY
**Open questions for a human:** HG-2 is required for this revised data-model and concurrency design after HG-2 was rejected. No unresolved technical questions remain; approving HG-2 permits design review and subsequent planning only after that explicit decision is recorded.
**Blocking findings:** None in the revised technical design. Implementation and planning remain blocked until HG-2 is explicitly approved; the pending human gate is not treated as an autonomous finding resolution.

### Changes since review cycle 1

- DR2-001: moved successful-batch lookup before availability checks and specified exact-stock and retry behavior.
- DR2-002: added the shared store monitor for job, part, stock, and reservation read/write snapshots and defensive-copy rules.
- DR2-003: completed status, `ApiError`, malformed JSON, path mismatch, null-line, and framework error handling while preserving Feature 1 booking mappings.
- DR2-004: retained the required HG-2 escalation and did not infer approval from HG-1.

### Bounded AC1-AC12 self-check

- AC1-AC2: stock lookup contract and unknown-part `404`/unchanged stock are explicit.
- AC3-AC6: one locked validation/allocation sequence provides complete success, insufficient, unknown, invalid, duplicate, and empty behavior.
- AC7-AC8: synchronized reservation listing has four-field lines, `[]` for an empty known job, and `404` for unknown jobs.
- AC9: successful-batch lookup precedes availability, handles exact stock and reordered canonical retries, and forbids duplicate stock decrements.
- AC10-AC12: Angular service/component boundaries cover lookup, submission, refresh, stable error display, and unchanged state on rejection.
