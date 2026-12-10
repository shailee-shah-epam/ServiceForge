| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 4 — Planner |
| **Agent** | planner-agent |
| **Inputs read** | `pipeline/orchestration.md`; `.github/hooks/README.md`; `pipeline/features/feature-2-parts-stock-reservation.md`; `pipeline/requirements/feature-2-requirements.md`; `pipeline/adr/feature-2-adr.md`; `pipeline/adr/feature-2-design-review.md`; `pipeline/decisions/feature-1-decisions.md`; `pipeline/decisions/feature-2-decisions.md`; `pipeline/approvals/feature-2-approvals.md`; all `.github/rules/*.md`; existing backend and frontend source |
| **Date** | 2026-12-10 |
| **Jira** | EPMINAI-6308 |
| **Branch** | EPMINAI-6308-feature-2-parts-stocks |

# Feature 2 — Implementation Plan

## 1. Component map

| Layer | File (path) | New / Modify | Responsibility | Spec/ADR item |
|---|---|---|---|---|
| Backend model | `backend/src/main/java/com/serviceforge/model/Part.java` | New | Additive `id`, `name`, `sku`, `quantityAvailable` stock model with defensive value/copy behavior. | Spec In scope; ADR MockDataStore |
| Backend model | `backend/src/main/java/com/serviceforge/model/PartReservation.java` | New | Immutable/defensive reservation line value: `partId`, `name`, `sku`, `quantity`. | Spec In scope; ADR response batch |
| Backend model | `backend/src/main/java/com/serviceforge/model/ReservationBatch.java` | New | Batch value: `id`, `jobId`, reservation lines; immutable to HTTP callers. | Spec In scope; ADR idempotency |
| Backend DTO | `backend/src/main/java/com/serviceforge/dto/ReservePartsRequest.java` | New | Top-level `{ reservations: [...] }` request shape. | ADR POST contract |
| Backend DTO | `backend/src/main/java/com/serviceforge/dto/ReservationLineRequest.java` | New | Request line `{ partId, quantity }` plus strict value parsing inputs. | ADR POST contract |
| Backend exception | `backend/src/main/java/com/serviceforge/exception/UnknownJobException.java` | New | Non-PII domain 404 for missing jobs. | ADR Error ownership |
| Backend exception | `backend/src/main/java/com/serviceforge/exception/UnknownPartException.java` | New | Non-PII domain 404 for missing parts. | ADR Error ownership |
| Backend exception | `backend/src/main/java/com/serviceforge/exception/InvalidReservationException.java` | New | Stable 400 for malformed/invalid reservation structure or quantities. | ADR Error ownership |
| Backend exception | `backend/src/main/java/com/serviceforge/exception/InsufficientStockException.java` | New | Stable 400 for insufficient requested stock. | ADR Error ownership |
| Backend exception/advice | `backend/src/main/java/com/serviceforge/exception/Feature2ExceptionHandler.java` | New | Scoped `@RestControllerAdvice` mapping Feature 2 domain and framework failures to `ApiError`; preserve Feature 1 404/409 handlers. | ADR scoped advice |
| Backend data | `backend/src/main/java/com/serviceforge/data/MockDataStore.java` | Modify | Add synchronized part, reservation-batch, batch-id state and seed data; synchronized job/part/reservation reads and atomic mutation; defensive copies. | Spec/ADR atomic model; Migration Safety |
| Backend service | `backend/src/main/java/com/serviceforge/service/PartReservationService.java` | New | Constructor-injected delegation between controllers and `MockDataStore`; no stock mutation outside the store. | ADR store-only authority |
| Backend controller | `backend/src/main/java/com/serviceforge/controller/PartController.java` | New | `GET /api/parts/{partId}` stock lookup and path/status/error mapping. | AC1-AC2 |
| Backend controller | `backend/src/main/java/com/serviceforge/controller/JobController.java` | Modify | Add reservation POST and job reservation GET routes while preserving existing `POST /api/jobs` and 404/409 behavior. | AC3-AC9; Feature 1 regression |
| Backend tests | `backend/src/test/java/com/serviceforge/data/MockDataStoreFeature2Test.java` or focused store-test class | New | Atomic allocation, rollback, idempotency, concurrency, snapshots, exact-stock, seed and migration behavior. | AC3-AC9 |
| Backend tests | `backend/src/test/java/com/serviceforge/controller/Feature2ControllerTest.java` | New | HTTP status/body contracts, malformed JSON, path mismatch, unknown/invalid/insufficient cases and Feature 1 regressions. | AC1-AC9 |
| Backend tests | `backend/src/test/java/com/serviceforge/service/PartReservationServiceTest.java` | New | Service delegation and batch/status semantics where useful; no controller-only behavior duplication. | AC3-AC9 |
| Frontend model | `frontend/src/app/models/part.model.ts` | New | Angular `Part` interface matching backend stock shape. | AC10 |
| Frontend model | `frontend/src/app/models/reservation.model.ts` | New | `ReservationLineRequest`, `ReservePartsRequest`, `ReservationLine`, `ReservationBatch` interfaces. | AC11-AC12 |
| Frontend service | `frontend/src/app/services/parts-reservation.service.ts` | New | The only HTTP layer: `getPart`, `reserveParts`, `getJobReservations`; `environment.apiBaseUrl` only. | ADR Angular service |
| Frontend component | `frontend/src/app/parts-reservation/parts-reservation.component.ts/.html/.css` | New | Screen state and delegated actions: job id, part id, quantity, lookup, lines, success/error. No HTTP or stock-allocation logic. | AC10-AC12 |
| Angular app | `frontend/src/app/app.module.ts` | Modify | Declare/import/register `PartsReservationComponent` and HTTP/Forms modules already present. | ADR UI mount |
| Angular app | `frontend/src/app/app.component.html` | Modify | Mount the Feature 2 component while retaining Feature 1 calendar. | ADR UI mount |
| Frontend tests | `frontend/src/app/parts-reservation/parts-reservation.component.spec.ts` | New | Lookup, submit/refresh, list, retries and safe error state; service isolation mocks. | AC10-AC12 |
| Frontend tests | `frontend/src/app/services/parts-reservation.service.spec.ts` | New | Exact HTTP paths and payloads using Angular test utilities. | AC10-AC12 |

## 2. Ordered steps

1. **Backend additive value models and DTOs** — add `Part`, `PartReservation`, `ReservationBatch`, `ReservePartsRequest`, and `ReservationLineRequest`. Use plain package-by-layer types and copied values. Add no database or persistence dependency.
   - **Done when:** files compile independently, payload classes expose only approved fields, and no existing `Job`, `Technician`, or `JobStatus` shape changes.

2. **Backend domain exceptions and scoped advice** — add the four Feature 2 exceptions plus a scoped advice type that maps stable `ApiError.message` values. Add/verify Jackson strictness and mapping for malformed JSON, nonnumeric path ids, missing body/list/fields, duplicate ids, null lines, fractional/wrong-type values, and overflow. Preserve the existing `JobController.bookJob` local 404/409 catches.
   - **Done when:** no framework default body or stack detail escapes Feature 2 endpoints and every named 400/404 case has one `message` field.

3. **Store seed and defensive read inventory** — in `MockDataStore`, add parts 1/2/3, empty reservation batches, and a batch-id sequence. Make existing and new job/part/reservation read/write methods `synchronized` as specified by the ADR, preserving existing seed and `nextJobId` behavior.
   - **Done when:** every Feature 1 seed/API consumer remains intact and all store snapshots are copies/free of backing mutable collections.

4. **Atomic store mutation** — implement `reservePartsAtomically(Long jobId, List<ReservationLineRequest> lines)` under the store intrinsic lock in the exact ADR validation, lookup, canonical-key, retry, availability, decrement, and batch-commit sequence. Reject duplicates, invalid quantities/ids, null elements, and overflow before mutation; sort only a copied line list for canonical key calculation.
   - **Done when:** no mutation occurs on any failure, exact retries return the original defensive batch with 200 semantics, and a new successful allocation creates one batch and decrements each distinct part once.

5. **Reservation service** — add `PartReservationService` with constructor injection. Delegate stock, lookup, mutation, and listing to `MockDataStore`; expose only approved service operations. Log resource ids/outcomes only if logging is added.
   - **Done when:** no controller or Angular code directly updates stock/reservations and the service contains no HTTP/body conversion logic.

6. **Stock and reservation controllers** — add `PartController`; add `GET` and `POST` routes to `JobController`. Return `ResponseEntity<T>`, 201 for first batch, 200 for exact retry, 200 array or [] for listing, and stable 404/400 ApiError failures.
   - **Done when:** each route matches its ADR status/body and path ids that are not positive integers return the exact stable path message.

7. **Frontend models and HTTP service** — add interfaces and `PartsReservationService` using `environment.apiBaseUrl`. Model first success and retry as `ReservationBatch`; model job listing as `ReservationLine[]`.
   - **Done when:** service tests prove exact paths and payload and no component uses `HttpClient`.

8. **Angular screen** — add and mount `PartsReservationComponent`. Keep only form state and UI text in the component; delegate lookup, POST, and listing to the service. On success refresh stock for every requested part and job reservations. On 400/404 read only `error.message`; on other failures show `Unable to process the request` and make no optimistic state change.
   - **Done when:** AC10-AC12 are observable in component tests and existing Feature 1 calendar remains mounted.

9. **Migration consumer inventory** — grep `Technician`, `Job`, `JobStatus`, `MockDataStore`, Angular models/services and existing Feature 1 controllers/tests. Update only consumers required by additive Feature 2 APIs; do not rename or remove existing fields or the booking sequence.
   - **Done when:** all existing callers compile and existing seeded job/status behavior remains unchanged.

10. **Test closure and verification** — add store, controller/service, and Angular tests mapped in §6, run Maven tests/package and Angular build/tests, and execute backend/frontend smoke tests below. Do not modify application behavior during verification.
    - **Done when:** every DoD/AC row has passing evidence or the workflow is returned `BLOCKED`/FAIL by the owning verification phase.

## 3. API contract

| Endpoint | Method | Request | Success status + body | Error statuses (400/404) + `ApiError` |
|---|---|---|---|---|
| `/api/parts/{partId}` | GET | No body; positive integer path id | `200`: `{id, name, sku, quantityAvailable}` | `400` `partId must be a positive integer`; `404` `No part with id {partId}` |
| `/api/jobs/{jobId}/parts/reservations` | POST | `{ "reservations": [{ "partId": 1, "quantity": 2 }] }` | First success `201`: `{id, jobId, reservations:[{partId,name,sku,quantity}]}`; exact successful retry `200`: original batch unchanged | `400` stable invalid/insufficient/duplicate/overflow message; `404` `No job with id {jobId}` or `No part with id {partId}` |
| `/api/jobs/{jobId}/parts/reservations` | GET | No body; positive integer path id | `200`: reservation-line array; known empty job `[]` | `400` `jobId must be a positive integer`; `404` `No job with id {jobId}` |

Stable POST 400 messages are the ADR values: missing/non-array `reservations` => `Reservations must contain at least one line`; null line => `Reservation line must not be null`; missing `partId` => `Reservation partId is required`; missing `quantity` => `Reservation quantity is required`; non-positive quantity => `Reservation quantity must be greater than zero for part id {partId}`; duplicate => `Duplicate part id {partId} in reservation request`; insufficient => `Insufficient stock for part id {partId}: requested {quantity}, available {available}`; integer/range violation => `Reservation quantity must be an integer between 1 and 2147483647`; malformed JSON => `Malformed JSON request`.

The implementation must not return framework metadata, stack traces, exception class names, raw request bodies, or PII. The sole `ApiError` shape is `{ "message": "..." }`.

## 4. Data & migration notes

- Add `List<Part> parts`, `List<ReservationBatch> reservationBatches`, and a reservation-batch id sequence to `MockDataStore`; add no JPA/JDBC/persistence dependency.
- Seed `1/Synthetic Brake Pad/SBP-001/12`, `2/Synthetic Oil Filter/SOF-002/8`, `3/Synthetic Spark Plug/SSP-003/20`; start with no reservations.
- Preserve `Technician`, `Job`, `JobStatus`, existing seed jobs, job-id sequence, and Feature 1 API behavior. Store reservation state resets on process restart.
- Use positive `int` quantities, `Integer.MAX_VALUE` limit, and `long`/guarded arithmetic for remaining stock. Canonical key excludes array order but includes `jobId` and sorted `(partId, quantity)` pairs.
- Duplicate `partId` entries are rejected, never combined. Failed requests are not cached.
- All parts, jobs, and reservation collections/read snapshots share the store intrinsic monitor. Return defensive copies; callers cannot mutate backing stock or a stored batch.
- Consumer inventory required in implementation: backend controllers/services/models/tests and frontend models/services/component/calendar. No field removal or rename is permitted.
- Reversible: Feature 2 classes/collections/routes/UI can be removed without changing existing `Job`, `Technician`, `JobStatus`, booking id sequence or Feature 1 API shapes.
- Multi-JVM/shared persistence remains out of scope and is not guaranteed by the process-local lock.

## 5. Hooks & guardrails touched

- **Approval writes:** Do not edit `pipeline/approvals/` directly. HG-1 and HG-2 are already recorded APPROVED in `pipeline/approvals/feature-2-approvals.md`; implementation begins only after later HG-3 approval. Phase 4 planning creates only this plan.
- **Destructive commands:** No reset, force-push, approval deletion or generated-file overwrite is authorized. Preserve unrelated worktree changes.
- **PII/secrets:** use only synthetic names/SKUs and numeric ids; never log bodies, customer values, tokens or exception payloads. Log only `jobId`, `partId`, and resource outcome if logging is required.
- **Scope:** no catalog CRUD, release/restock/cancellation, low-stock alerts, warehouse/van stock, pricing, billing, partial reservation, authentication/authorization, or scheduling redesign.
- **Frontend:** no component `HttpClient`; use the service and `environment.apiBaseUrl`. Run normal build/test/lint; do not depend on conditional ESLint autofix.
- **Data/concurrency:** implementation/review has a data-mutation and model-change HG-4 trigger; it must not be omitted merely because code review finds no defect.
- **HG-3:** this plan is the only Phase 4 artifact and the handoff asks for explicit human approval before implementation.

## 6. Test plan

| DoD item / AC | Test type | Key inputs | Expected result |
|---|---|---|---|
| AC1 / retrievable stock | Store + MockMvc/controller unit | `GET /api/parts/1`, seed 12 | `200`; exact `id/name/sku/quantityAvailable`; stock remains 12. |
| AC2 / unknown stock | Controller unit | `GET /api/parts/999` | `404`; `{message:"No part with id 999"}`; stock unchanged. |
| AC3 / valid full reservation | Store + controller integration | Existing job 1/2/3; 1 x 2; one/multi-part sufficient stock | First `201`; each quantity decremented once; batch/list visible exactly once. |
| AC4 / insufficient atomic rollback | Store + controller concurrency unit | One valid and one insufficient line; later-line failure; exact boundary | `400` Insufficient; before/after stock and reservations identical; no partial batch. |
| AC5 / unknown job/part | Controller/store unit | Missing job and missing part ids | `404` stable ApiError; no mutation for either resource. |
| AC6 / invalid quantity/list | Raw JSON + controller/store unit | missing/null/zero/negative quantity; missing/null/empty/non-array list; null line; duplicate id | `400` exact stable message; no state mutation. |
| AC7 / reservation listing | Controller/store unit | Successful one/multi-batch job | `200` array of only `partId/name/sku/quantity`; each successful line appears once. |
| AC8 / unknown/empty listing | Controller/store unit | Missing job id; known job with no batch | Missing `404`; known empty `200 []`. |
| AC9 / exact retry | Store/controller integration | 12 -> 0 then identical retry; retry after other job consumes stock; reordered lines | Retry `200`, original batch id/body, no extra batch/line, stock unchanged. |
| AC9 / changed retry payload | Store unit | changed quantity/set/different job | New key and allocation only if stock permits; failed key never cached. |
| AC9 / concurrent identical | Store concurrency test | Barrier for two identical requests (including reordered lines) | One `201`, one `200`, same batch id, one stock decrement, one line set. |
| AC9 / concurrent different | Store concurrency test | Two jobs exceed a shared stock total | No negative stock/partial batch; one success and loser `400` or both success if stock permits. |
| AC10 / Angular stock lookup | Component/service test | Known part id 1 | Name, SKU and quantity display; GET exact URL. |
| AC11 / Angular submit/refresh | Component/service test | Job 1, lines 1 x 2 and 2 x 1 | Success text, stock for every part refreshed, reservation list refreshed after 201 or 200. |
| AC12 / Angular rejected request | Component/service test | 400/404 invalid/unknown/insufficient/empty | Safe `error.message` or generic non-PII error shown; existing stock/list state and no optimistic mutation retained. |
| DoD / seeded stock | Store/controller test | Startup seed | Part 1/2/3 retrievable with specified synthetic values. |
| DoD / atomic complete success | Store/controller test | Multi-part sufficient request | Every decrement and batch commit visible together. |
| DoD / all rejection unchanged | Store/controller matrix | invalid/unknown/insufficient/duplicate/empty | 400/404 ApiError and stock/reservation snapshots unchanged. |
| DoD / complete Angular workflow | Frontend test suite | lookup + submission + listing | User can complete all three backend workflows. |
| Migration / consumers | Compile + grep + regression tests | Existing Feature 1 controller/service/model files | No existing field/seed/booking contract change; Feature 1 tests pass. |
| Feature 1 / booking regression | Existing Maven suite plus new tests | Existing technician/book job cases | Existing 404/409 behavior, scheduled jobs and seed calendar remain intact. |
| Security / strict type parsing | Raw JSON controller test | 1.5, numeric string, boolean, null, overflow, positive boundary | Fraction/wrong-type/overflow rejected 400; no stock/batch mutation; valid integer 2147483647 only as documented range behavior. |
| Security / ingress/resource bound | HTTP/config test | below/at/above configured body limit and chunked body | Oversize is safely rejected with approved 400 `ApiError` and unchanged store; no unbounded backing collection. |
| Security / extra fields and PII | Raw JSON/controller test | Unknown fields and synthetic fixture values | Unknown fields do not mutate stock/batch ownership; responses/logs remain non-PII and contain no payload/stack. |
| Concurrency / snapshots | Store barrier test | Concurrent POST plus GET/list/booking | Readers see pre/post complete snapshots, no partial batch/decrement or backing-copy mutation. |

## 7. Verification plan

- Backend: `cd backend && mvn -q test`, then `mvn -q package`.
- Frontend: `cd frontend && npm install`, `npm test -- --watch=false` when configured, and `npm run build`.
- Start backend: `cd backend && mvn spring-boot:run` (http://localhost:8080).
- Start frontend: `cd frontend && npm start` (http://localhost:4200).
- Stock smoke: `GET /api/parts/1` expects 200 and 12 units.
- Success smoke: `POST /api/jobs/1/parts/reservations` with 1 x 2 expects 201, stock 10, and one batch/line list.
- Retry smoke: repeat the exact payload expects 200, original batch id/body, stock 10 and no duplicate line.
- Unknown smoke: unknown part 999 or job 999 expects 404 with the exact `ApiError.message` and no state change.
- Insufficient smoke: request part 2 quantity 9 against seed 8 expects 400; stock remains 8 and job reservations unchanged.
- Invalid smoke: empty list, duplicate part, zero quantity, malformed JSON and null line each expect 400 and unchanged state.
- Exact-stock smoke: reserve 12 from part 1, expects 201 stock 0; repeat expects 200 stock 0 and original batch.
- Reader smoke: run concurrent identical/different POSTs and GET/list calls; every writer commits atomically and readers observe complete snapshots.
- Angular smoke: query part 1; submit a valid one-or-more-part request; verify success, refreshed stock and reservations; submit an invalid/insufficient request and verify safe error plus unchanged successful UI state.
- Migration smoke: rerun existing calendar/job tests and grep all existing model consumers for accidental field/contract changes.

## 8. Risks & assumptions

- **Approved data-model/concurrency risk:** process-local synchronization is correct for this mock process only. A later multi-JVM or shared/persistent deployment requires a new ADR and transactional/distributed locking decision.
- **Strict input assumption:** JSON numeric fields are bounded integer tokens only; numeric strings, fractions, booleans and overflow are rejected with stable 400 bodies. This is the safe implementation interpretation of the approved security checkpoint, not a new API success behavior.
- **Ingress/resource assumption:** the implementation should configure a concrete local HTTP/JSON request-size limit and test rejection below/at/above it, rather than relying only on catalog cardinality. Framework-body-size status ownership must remain a stable 400 `ApiError` where reachable by scoped advice.
- **Feature 1 overlap risk:** no scheduling change is authorized. The existing Feature 1 exact-start overlap bug remains outside scope; Feature 2 stock reservation validates job existence only and must not repair it as a side effect.
- **Idempotency key assumption:** only exact successful payloads share a key. Array order is canonicalized, while duplicate part ids remain 400 and changed quantity/set/job creates a separate key.
- **No authorization contract:** the UI and endpoints do not establish dispatcher identity or role authorization. Any such policy requires a separate scope/security decision and gate.
- **Mock reset:** stock and reservations reset after restart; smoke tests must seed or re-query initial values rather than assume persistence.
- **Open review findings DR2-005/006:** HG-2 is explicitly APPROVED in the current approval log. They should be implemented as bounded ingress and strict numeric controls within the approved security checkpoint. If an implementation conflict requires a new status/message or ingress contract outside this plan, developer work must stop and route back through ADR/design review rather than silently changing behavior.

## Handoff

**Verdict:** READY
**Open questions for a human:** None blocking implementation under the recorded HG-2 approval. Operational follow-ups requiring future design decisions are: whether a production deployment uses authentication/authorization, whether shared/persistent inventory replaces the mock store, and the exact deployment-specific ingress limit value. Product scope remains duplicate rejection, exact-payload idempotency, and no restocking/release behavior.
**Blocking findings:** None for this approved plan. Implementation remains gated by HG-3 before code or tests may be edited.
