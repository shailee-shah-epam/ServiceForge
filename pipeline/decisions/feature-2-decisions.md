| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 2 — Design Architect |
| **Agent** | architect-agent |
| **Inputs read** | Feature 2 spec and requirements; Feature 1 decisions; Feature 2 approved ADR inputs; existing code and repository rules |
| **Date** | 2026-12-10 |

# Feature 2 — Decision Log

## Decision: reservation mutation is atomic and serialized in MockDataStore

**What was decided:** Every reservation POST executes structural validation, job/part identity checks, canonical-key lookup, all stock availability checks, stock decrements, and reservation-batch creation inside one `synchronized MockDataStore.reservePartsAtomically(...)` operation. No stock or reservation collection changes occur unless every check passes.

**Why it matters beyond Feature 2:** Future inventory features must preserve one repository-level invariant: stock and reservations are committed together under the store monitor, not checked and mutated by separate unlocked calls.

**Where it lives in code:** `backend/src/main/java/com/serviceforge/data/MockDataStore.java`, `backend/src/main/java/com/serviceforge/service/PartReservationService.java`, `backend/src/main/java/com/serviceforge/controller/JobController.java`.

## Decision: exact successful payload retries are resolved before availability checks

**What was decided:** The canonical key is `jobId + sorted (partId, quantity)` pairs. After structural validation and job/part identity checks, a successful batch is looked up before availability for a new allocation. A matching successful batch returns `200`, the original batch id and body, with no stock or reservation mutation. Availability is evaluated only for a key with no successful batch.

**Why it matters beyond Feature 2:** Idempotency and retry safety must remain correct when stock is exhausted or when another request consumes stock after the first success. A retry must not be confused with a new allocation.

**Where it lives in code:** `MockDataStore.reservePartsAtomically(...)`, `PartReservationService`, and the reservation POST response in `JobController`. Failed requests are not cached.

## Decision: duplicate part ids in one request are rejected

**What was decided:** `POST /api/jobs/{jobId}/parts/reservations` returns `400` if the same `partId` appears more than once. It does not combine quantities. Array reordering of distinct lines is canonicalized for idempotency only after duplicate rejection.

**Why it matters beyond Feature 2:** Callers submit one line per part id so keys, stock checks, and listings remain unambiguous.

**Where it lives in code:** `ReservePartsRequest`/`ReservationLineRequest` validation and `MockDataStore.reservePartsAtomically(...)`.

## Decision: readers and writers share one store snapshot lock

**What was decided:** Methods reading or mutating `jobs`, `parts`, or `reservationBatches` use the same `synchronized` `MockDataStore` monitor. Multi-part mutation executes as one critical section. Job booking and Feature 2 read/write methods coordinate with the same monitor. Read and snapshot methods return defensive copies and never expose mutable backing collections or partially constructed batches.

**Why it matters beyond Feature 2:** Future inventory readers must observe committed complete state and must not assume array copying alone provides thread-safe publication. It also makes a reservation submitted after a booking call returns see the persisted job.

**Where it lives in code:** `backend/src/main/java/com/serviceforge/data/MockDataStore.java`.

## Decision: REST success and error shapes are fixed and complete

**What was decided:** Stock lookup is `200` with `Part`; first reservation success is `201`, exact retry success is `200`, and job reservation listing is `200` with a list or `[]`. Unknown jobs/parts are `404` with `ApiError`; invalid input, duplicate ids, malformed JSON, path id mismatch, empty/null lines, and insufficient stock are `400` with `ApiError`. Feature 1 booking handlers retain their existing `404/409` behavior. No stack details or PII are returned.

**Why it matters beyond Feature 2:** Angular and later API consumers can map every documented failure consistently and no framework default body or Feature 1 booking regression will leak through Feature 2 routes.

**Where it lives in code:** `backend/src/main/java/com/serviceforge/controller/PartController.java`, `backend/src/main/java/com/serviceforge/controller/JobController.java`, scoped REST advice, `backend/src/main/java/com/serviceforge/dto/ApiError.java`, and Feature 2 service exceptions.

## Decision: the mock data model is additive and reversible

**What was decided:** Parts and reservation batches live in `MockDataStore`, seed at startup, and reset on restart. The model change adds `Part`, `PartReservation`, `ReservationBatch`, and reservation collections without renaming/removing existing `Job`, `Technician`, or `JobStatus` fields or changing job-id sequencing. Removing Feature 2 must not alter those existing consumers.

**Why it matters beyond Feature 2:** Later features must not depend on in-memory reservation state surviving restart and must inventory Angular/backend consumers before changing existing model shapes.

**Where it lives in code:** `MockDataStore`, `Part`, `PartReservation`, `ReservationBatch`, and Feature 2 Angular models/services/component.

## Decision: security and authorization remain within scope boundaries

**What was decided:** The design uses synthetic data, positive bounded integers, stable non-PII errors, catalog-bounded batches, no secret/PII logging, and store-only mutation. It does not introduce authentication or authorization because no such contract is in the approved scope. External or horizontal persistence requires a separate security/concurrency decision.

**Why it matters beyond Feature 2:** The UI and backend must not imply protected-dispatcher authorization that the mock application does not implement. OWASP-safe input and mock-store integrity checks remain mandatory for implementation.

**Where it lives in code:** Feature 2 DTO/service/controller validation, scoped REST advice, Angular error display, and `MockDataStore`.

## Decision: implementation specifics that complete the approved design

**What was decided:** (1) `Part`, `PartReservation` and `ReservationBatch` are immutable; the store replaces a `Part` on decrement, so snapshots cannot mutate backing stock. `ReservationResult(batch, created)` carries the 201-vs-200 distinction. (2) Body ids and quantities are parsed by `StrictIntegerDeserializer` (JSON integer tokens within long range only); a bad `quantity` token (fraction, string, boolean, overflow) returns the integer-range message, a bad `partId` token returns `Malformed JSON request`, and a non-array `reservations` returns the at-least-one-line message. (3) A non-positive `partId` in a body line is treated as an unknown part (`404`), not a new message. (4) Ingress is capped by `ReservationBodyLimitFilter` at 16 KiB on the reservation POST only, counting bytes as they are read (declared-length and chunked alike); an oversize body surfaces as `Malformed JSON request`, reusing an approved message rather than adding one. (5) `Feature2ExceptionHandler` re-throws unreadable-body errors for any route other than the reservation POST, so Feature 1 `POST /api/jobs` keeps its framework-default behaviour. (6) The first insufficient part is reported in ascending part-id order.

**Why it matters beyond Feature 2:** Later inventory work must keep these approved messages and the 16 KiB cap in step with the API contract, and must not widen the advice to Feature 1 routes.

**Where it lives in code:** `model/*`, `dto/StrictIntegerDeserializer.java`, `config/ReservationBodyLimitFilter.java`, `exception/Feature2ExceptionHandler.java`, `data/MockDataStore.java`.

## Handoff

**Verdict:** READY
**Open questions for a human:** HG-2 approval is mandatory for the revised data-model and concurrency design. No additional product or technical question is unresolved.
**Blocking findings:** None in the revised decision log. HG-2 remains pending explicit human approval.
