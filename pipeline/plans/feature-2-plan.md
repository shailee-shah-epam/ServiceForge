# Feature 2 — Implementation Plan

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 4 — Planner |
| **Agent** | planner-agent |
| **Inputs read** | `pipeline/features/feature-2-parts-stock.md`; `pipeline/requirements/feature-2-requirements.md`; `pipeline/adr/feature-2-adr.md`; `pipeline/adr/feature-2-design-review.md`; `pipeline/decisions/feature-1-decisions.md`; `pipeline/decisions/feature-2-decisions.md`; `.github/rules/*.md`; `.github/hooks/README.md`; `.claude/skills/build-code-skill/SKILL.md`; `.claude/skills/migration-safety-skill/SKILL.md`; backend and frontend source reality |
| **Date** | 2026-12-09 |

## 1. Component map

| Layer | File (path) | New / Modify | Responsibility | Spec/ADR item |
|---|---|---|---|---|
| Model | `backend/src/main/java/com/serviceforge/model/Part.java` | New | Add `id`, `name`, `sku`, `quantityAvailable` with accessors; seeded synthetic data only | AC1–AC6; ADR Part model |
| Model | `backend/src/main/java/com/serviceforge/model/PartReservation.java` | New | Internal line keyed to `jobId`, `partId`, `name`, `sku`, `quantityReserved`; never serialize directly | AC3, AC7, AC9; ADR reservation model |
| Data | `backend/src/main/java/com/serviceforge/data/MockDataStore.java` | Modify | Seed parts; retain `reservationsByJob`, successful idempotency batches, and one synchronized all-or-nothing reservation operation; add synchronized stock/job/reservation reads | DoD atomicity; AC2–AC9; ADR MockDataStore |
| Service | `backend/src/main/java/com/serviceforge/service/PartReservationService.java` | New | Call only the store's single synchronized reservation operation; map store outcomes to service outcomes and DTOs; no separate read/check/write sequence | AC3–AC9; ADR service layer |
| DTO | `backend/src/main/java/com/serviceforge/dto/ReservePartsRequest.java` | New | Request wrapper `reservations`; validate presence/non-empty | AC6; ADR request DTO |
| DTO | `backend/src/main/java/com/serviceforge/dto/ReservationLineRequest.java` | New | Line fields `partId`, `quantity`; validate present positive integer | AC6; ADR line request |
| DTO | `backend/src/main/java/com/serviceforge/dto/ReservationBatchResponse.java` | New | Public batch `jobId` plus reservation-line list | AC3, AC9; ADR response DTO |
| DTO | `backend/src/main/java/com/serviceforge/dto/ReservationLineResponse.java` | New | Public line `id`, `name`, `sku`, `quantityReserved`; map `partId` to `id` | AC3, AC7, AC9; cycle-2 DR-1 |
| Controller | `backend/src/main/java/com/serviceforge/controller/PartController.java` | New | `GET /api/parts/{partId}` stock lookup with `200`/`404` and `ApiError` | AC1–AC2; ADR |
| Controller | `backend/src/main/java/com/serviceforge/controller/JobController.java` | Modify | Add `POST/GET /api/jobs/{jobId}/parts/reservations`; preserve existing `POST /api/jobs` behavior; constructor-inject the reservation service | AC3–AC9; ADR |
| Error handling | `backend/src/main/java/com/serviceforge/controller/ApiExceptionHandler.java` or equivalent | New | Translate binding/type/JSON/validation failures to `400 ApiError`; never expose exception internals | AC6; ADR binding/type validation |
| Tests | `backend/src/test/java/com/serviceforge/service/PartReservationServiceTest.java` | New | Unit-test stock, references, atomicity, exact stock, empty/duplicate/invalid lines, idempotent repeats, and concurrency | AC2–AC9; DoD |
| Tests | `backend/src/test/java/com/serviceforge/controller/PartControllerTest.java` | New | Controller HTTP tests for stock success/not-found and stable `ApiError` JSON | AC1–AC2 |
| Tests | `backend/src/test/java/com/serviceforge/controller/JobControllerTest.java` | New | POST/GET status, payload mapping, binding errors, unknown job/part, insufficient stock, and idempotent repeat responses | AC3–AC9; cycle-2 DR-1 |
| Tests | `backend/src/test/java/com/serviceforge/data/MockDataStoreConcurrencyTest.java` | New | Concurrent reserve calls prove no oversubscription and exactly-one successful canonical repeat where applicable | AC9/concurrency edge; ADR |
| Frontend | No file in `frontend/src/**` | None | Feature 2 remains backend-only; no Angular model, service, HTTP call, or component change | ADR Angular decision; out-of-scope UI |

## 2. Ordered steps

1. **Add the Part and reservation models.** Add `Part` and `PartReservation` under `model`, with only the approved fields and accessors. Completion: both classes compile and no PII or secret values appear in them.
2. **Extend the mock store with seeded parts and reservation state.** In `MockDataStore`, add a `Map<Long, Part>`, `reservationsByJob`, and successful idempotency batch storage; seed deterministic synthetic part IDs 1–3 with enough stock for exact-stock and insufficient-stock tests. Completion: existing Technician/Job seed behavior and Feature 1 job IDs remain unchanged.
3. **Implement the store's single synchronized reserve operation.** Inside `reservePartsForJob`, validate job existence, structural/quantity/duplicate conditions, unknown parts, stock, canonical key, and idempotency precedence; calculate local committed stock/reservation changes and commit only after every check passes. Use local copies or staged decrements, not separate read/check/write calls. Completion: service and controller never call a separate store check/decrement sequence, and failed/concurrent batches leave state unchanged unless successful.
4. **Add synchronized store reads.** Implement/modify `findPart`, `getPart`, and `getReservationsForJob` with monitor-safe consistency, preserving existing store behavior. Completion: stock and reservation reads observe the synchronized state; no new external store is introduced.
5. **Add request and response DTOs.** Create validation-annotated request classes and public batch/line response classes; use `ReservationLineResponse(id, name, sku, quantityReserved)` for POST and GET. Completion: duplicate `partId` is left as a service/store `400`, no `partName` field exists in any public response, and malformed quantities bind to `400`.
6. **Add the service orchestration layer.** Implement `PartReservationService` constructor-injected with `MockDataStore`, with store exception mapping only: unknown job/part `404`, structural/duplicate/insufficient stock `400`, repeated successful canonical request `200`, first success `201`. Completion: no stock read/check/write logic is duplicated in the service or controller.
7. **Add REST advice and binding/type validation.** Implement `@RestControllerAdvice` for validation violations, malformed JSON, and non-numeric quantity so the response is `400` with an `ApiError.message` and no exception internals. Completion: direct Spring binding failures use the approved safe message convention.
8. **Add the stock controller and reservation endpoints.** Add `PartController` and modify `JobController` or add a dedicated reservation controller; use constructor injection and `ResponseEntity<T>` for stock, POST, and GET. Completion: routes and status/body behavior match §3; existing Feature 1 booking route remains compiled and unchanged.
9. **Write unit, controller, and concurrency tests.** Add only tests for the feature's approved acceptance criteria and edge cases; assert stock and reservations remain unchanged on every failure. Completion: every row in §6 is executable and maps to actual test methods.
10. **Run and record verification.** Execute Maven tests/package and backend smoke requests; no frontend build change is needed for Feature 2, but run the existing frontend build only if repository baseline verification requires no Angular source modification. Completion: the tester produces actual PASS evidence or a scoped FAIL/BLOCKED verdict; this plan is not itself altered to make a failing test pass.

## 3. API contract

| Endpoint | Method | Request | Success status + body | Error statuses (400/404) + `ApiError.message` |
|---|---|---|---|---|
| `/api/parts/{partId}` | GET | Path `partId` | `200` `{id, name, sku, quantityAvailable}` | `404` `No part with id {partId}`; no mutation |
| `/api/jobs/{jobId}/parts/reservations` | POST | `{ "reservations": [{ "partId": 1, "quantity": 2 }] }` | First successful request `201`; identical canonical repeated request `200`; both `{jobId, reservations:[{id,name,sku,quantityReserved}]}` | Unknown job `404` `No job with id {jobId}`; unknown part `404` `No part with id {partId}`; empty/missing list `400` `Reservations must not be empty`; missing/null/non-numeric/zero/negative quantity `400` `Quantity must be a positive integer`; duplicate `partId` `400` `Duplicate part id {partId}`; insufficient stock `400` `Insufficient stock for part id {partId}`; no partial writes |
| `/api/jobs/{jobId}/parts/reservations` | GET | Path `jobId` | `200` `[{id,name,sku,quantityReserved}]`; known job with no successful reservations `200 []` | Unknown job `404` `No job with id {jobId}` |

Validation precedence: unknown `jobId` before POST line validation; structural/quantity/duplicate checks before unknown part lookup; unknown part before stock sufficiency; stock sufficiency after all reference checks. Repeated POST canonicalization sorts `partId` ascending and retains quantity, so line order has no semantic effect. Only successful batches enter the idempotency map.

## 4. Data & migration notes

- Add `Part` and `PartReservation` as new in-memory types; no existing `Technician`, `Job`, `JobStatus`, or job-id fields change.
- Seed only synthetic parts in `MockDataStore`; reset all parts, reservation lines, and idempotency entries on application restart.
- Add `Map<Long, Part> parts`, `Map<Long, List<PartReservation>> reservationsByJob`, and `Map<String, ReservationBatch> successfulReservationsByIdempotencyKey` without a database or external dependency.
- Preserve all existing Feature 1 mock jobs and technicians. Migration-safety consumer checks: grep `backend/src` and `frontend/src/app/models/` plus `frontend/src/app/services/` for `Job`, `Technician`, `MockDataStore`, and new Part types; no existing model field or public Feature 1 DTO may be renamed or removed.
- No Angular model/service/component migration is needed because Feature 2 explicitly adds no frontend consumer. The existing frontend remains source-compatible.

## 5. Hooks & guardrails touched

- Apply scope-fidelity: implement only this feature's in-scope backend endpoints and data; do not add cancellation/release, restocking, catalog CRUD, alerts, UI, warehouses, pricing, or partial reservations.
- Apply the no-PII/no-secrets rule: synthetic seed names/SKUs and test fixtures only; log only `jobId`, `partId`, and non-sensitive status/outcome identifiers.
- The approval hook protects `pipeline/approvals/`; no plan activity records or edits an approval. HG-3 is required after this artifact; implementation must not start until an explicit HG-3 approval is recorded through the canonical tracker.
- Host hook availability is not assumed. Apply approval, destructive-action, write, privacy, and secret policies manually.
- Frontend ESLint autofix is conditional; no frontend source edits are planned, so it is not applicable rather than a substitute for build verification.
- The tracked Feature 1 `TRAVEL_BUFFER_MINUTES = 45` rule is not applied to stock arithmetic or reservation conflicts. The existing source's booking-overlap bug is a separate Feature 1 defect and must not be silently redesigned or fixed inside Feature 2.

## 6. Test plan

| Definition-of-Done item / AC | Test type | Key inputs | Expected result |
|---|---|---|---|
| DoD seeded stock retrievable; AC1 | Controller/unit stock lookup | Seeded part ID 1 | `200` `{id,name,sku,quantityAvailable}` |
| AC2 unknown stock part | Controller stock lookup | Unknown part ID | `404 ApiError`, stock collections unchanged |
| AC3 valid existing-job batch | Service/controller POST | Existing seeded job ID; valid part 1 quantity 2 | `201`, each requested quantity decremented, reservation line(s) visible under job |
| AC4 insufficient mixed batch | Service atomicity test | One sufficient line plus one quantity above stock | `400`, no stock decrement and no reservation append |
| AC5 unknown job/unknown part; DoD | Service/controller POST | Unknown job; known job plus unknown part | Job/part `404`, no state mutation |
| AC6 invalid quantity/list/structural input | DTO/controller and service tests | `[]`, missing list, missing/null/non-numeric/zero/negative quantity | `400 ApiError`, no mutation |
| AC6 duplicate part entries | Service/controller POST | Same `partId` twice | `400 Duplicate part id`, no stock/reservation write |
| AC7 retrieve successful reservations | Controller GET | Known job with one/multiple successful batch lines | `200`, exact `{id,name,sku,quantityReserved}` lines |
| AC8 unknown or empty job reservations | Controller GET | Unknown job; known job never reserved | Unknown `404`; known `200 []` |
| AC9 repeated identical POST | Service/controller repeat test | Identical job/canonical lines posted twice; also reversed line order if applicable | First `201`, repeat `200`, no second decrement, one line per successful part, original batch shape returned |
| Concurrency/oversubscription edge | Store concurrency test | Concurrent requests against one remaining stock unit | One succeeds, later cannot oversubscribe; failed stock/reservation state remains consistent; identical successful requests return original batch |
| Exact-stock boundary | Store/service test | Quantity exactly equal to available stock | `201`/success and stock becomes zero |
| Retry after failure | Idempotency test | A failed batch using an otherwise retryable key | `400`/`404`, no successful key recorded; subsequent corrected or repeated legal request may succeed normally |
| Quantity/line ordering semantics | Store canonicalization test | Same job/lines in different order; quantity changed | Reordered identical batch returns repeat `200`; changed quantity is a distinct request and follows stock/availability rules |
| Binding/type safety | Controller advice test | Non-numeric JSON quantity, malformed JSON, missing fields | `400 ApiError`, no mutation, no internal exception exposure |
| Synthetic data/PII | Seed/data test/inspection | Seeded parts and test fixtures | No PII/secrets/customer identity in part data or fixtures |

## 7. Verification plan

- Build and test: `mvn -q test`, then `mvn -q package` from `backend/`.
- Start: `mvn spring-boot:run` from `backend/` and wait for `http://localhost:8080`.
- Stock smoke: `GET /api/parts/1`; verify `200` and record the returned quantity before mutation.
- Reservation smoke: `POST /api/jobs/1/parts/reservations` with a seeded valid part and positive quantity; verify `201`, then GET the reservation list and verify the public line shape.
- Idempotency smoke: repeat the exact POST with identical canonical lines; verify `200`, no extra decrement, and no duplicate reservation line.
- Failure smoke: submit insufficient stock, unknown job, unknown part, duplicate part IDs, empty list, and invalid quantities; verify `400` or `404` `ApiError` and unchanged state.
- Concurrency smoke: where executable, run two or more synchronized POST requests against the same small stock; verify no quantity below zero and at most the available stock is reserved.
- Existing baseline: run relevant existing Maven tests to detect regression in Feature 1; frontend `npm run build` is not expected to change and only baseline verification is needed if the implementation environment remains configured.

## 8. Risks & assumptions

- **Single-instance concurrency risk:** JVM synchronization coordinates only one process replica. The in-process design is sufficient per ADR; multiple application instances would require a separate persistence/cross-instance decision.
- **Existing jobs:** reservation validation requires a job to exist in `MockDataStore.jobs`; this plan does not repair or expand booking scheduling logic.
- **Seeded stock values:** specific quantities and names are implementation details but must deterministically support exact-stock and insufficient-stock tests. No real inventory data is assumed.
- **Duplicate lines:** rejected, not combined, per approved ADR and HG-1 clarification.
- **Idempotency identity:** derived from job ID plus sorted part ID/quantity pairs, no client `Idempotency-Key` header is added.
- **Response shape:** POST and GET share `ReservationLineResponse`; internal `PartReservation` must never leak directly.
- **No Angular code:** UI work is out of scope, so frontend source and endpoints are not changed.
- **Failure precedence:** unknown job is checked before POST structural validation; known job with duplicate/unknown part/insufficient-stock follows the ADR precedence exactly.
- **Code-reality note:** current `MockDataStore` and `TechnicianAvailabilityService` do not yet implement the Feature 2 state or Feature 1's interval-overlap fix even though the Feature 1 decision log says it is fixed. This is not a conflict for the Feature 2 ADR because reservation design is independent of job scheduling time; it is out-of-scope to change Feature 1 in this plan.

## Handoff

**Verdict:** READY
**Open questions for a human:** None
**Blocking findings:** None
