# Feature 2 — ADR Design Review (cycle 3)

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock Check and Job Parts Reservation (EPMINAI-6308) |
| **Phase** | 3 — Design Review |
| **Agent** | design-reviewer-agent |
| **Mode** | Pipeline, sub-agent to architect-agent. Cycle 3. Cycle 2 content was replaced; its IDs are kept in the summary table below. |
| **Inputs read** | [feature-2-adr.md](feature-2-adr.md) (revised, including "Changes since review cycle 2"), [feature-2-design-review.md](feature-2-design-review.md) (cycle 2, before overwrite), [feature-2-stocks-parts-reservation.md](../features/feature-2-stocks-parts-reservation.md) (A1–A11, Q1–Q6, DoD 1–26), [feature-2-requirements.md](../requirements/feature-2-requirements.md) (AC1–AC29), [feature-2-approvals.md](../approvals/feature-2-approvals.md) (HG-1 APPROVED 13:03:55Z; HG-2 REJECTED 12:25:49Z), [feature-2-decisions.md](../decisions/feature-2-decisions.md), [feature-1-decisions.md](../decisions/feature-1-decisions.md), `.github/rules/*.md`, `.github/skills/design-review-skill/SKILL.md`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/angular.json`, `backend/pom.xml`, backend `Job`, `JobStatus`, `MockDataStore`, `JobController`, `ApiError`, `BookJobRequest`, `TechnicianAvailabilityService`, frontend `technician.service.ts`, `job.model.ts`, `app.module.ts`, `app.component.html`, `environment.ts` |
| **Date** | 2026-12-14 |

Loop limit: [review-severity-and-loop-limits.md](../../.github/rules/review-severity-and-loop-limits.md) allows 2 design-review cycles. This is cycle 3, so the limit is exceeded.

Stale memory line: an older memory entry gives a 400 cap. The ADR has no 400 cap (no `@Max`, and quantities above 10 return `409` at step 5). The entry is not treated as a finding.

## Test cases vs. ADR coverage

Checked against spec A10 (steps 1 to 7) and the ADR "Validation order" list.

| Case | Spec or requirement expects | ADR result | Status |
|---|---|---|---|
| Quantity 0, negative or missing | `400` (DoD 10, AC10) | step 1 | Covered |
| Empty parts list; same part twice | `400` (DoD 11, AC11, AC12) | step 1 (duplicate check first in service) | Covered at service level only (F1) |
| Unknown job, valid body | `404` (DoD 8, AC8) | step 2 | Covered at service level only (F1) |
| Unknown job, quantity 11 | `404` (DoD 8, line above cap) | step 2, before cap | Covered |
| `COMPLETED` job, valid body | `409` (DoD 9, AC9) | step 3 | Covered at service level only (F1) |
| `COMPLETED` job, quantity 11 | `409` (DoD 9) | step 3, before cap | Covered |
| Unknown part, `SCHEDULED` job | `404` (DoD 12, AC13) | step 4 | Covered at service level only (F1) |
| Unknown part, `COMPLETED` job | `409` (DoD 9 applies first, N8) | step 3 | Covered |
| Quantity 11, Spark Plug stock 20 | `409` by cap, stock unchanged (DoD 25, AC27) | step 5 | Covered at service level only (F1) |
| Quantity 11, Brake Pad Set stock 10 | `409` by cap (A10) | step 5 | Covered |
| Quantity 6, Oil Filter stock 5 | `409` by stock (AC7 boundary) | step 6 | Covered |
| Quantity 10, stock 10 | `201`, stock 0 (DoD 25, AC29) | steps 5 and 6 pass; apply | Covered |
| Quantity 10, stock 5 | `409` by stock | step 6 | Covered |
| 10 concurrent requests, 1 unit each, stock 5 | 5 × `201`, 5 × `409`, Available 0, Reserved 5 (DoD 13, AC14) | single store-wide lock | Covered |
| Apply fails on a later line | `500` `ApiError`, all stock unchanged, no `201` (DoD 26, AC28) | step 7a rollback; test `applyFailureOnLaterLineRollsBackEarlierLines` | Covered |

## Cycle 2 findings: verification (summary of cycle 2 IDs)

| ID | Cycle 2 severity | Cycle 2 problem (short) | Addressed? | Evidence |
|---|---|---|---|---|
| N1 | BLOCKER | Cap as `400` in step 1 broke DoD 7–9 and 12 for quantities above 10 | Addressed | Human decision at HG-1 APPROVED 13:03:55Z (A10: cap `409` after job and part checks). ADR steps 1 to 7 match A10. `@Max(10)` removed. No 400 cap remains. |
| N2 | MAJOR | Spec and requirements still showed Q6 open | Addressed | Spec open questions: "Q6 is closed: the per-line cap of 10 units is decided in A10". Requirements: Q6 "decided, not open"; edge cases for AC27 and AC29. Both are HG-1 APPROVED revisions. |
| N3 | MAJOR | No failure-injection test for partial apply; M2 row marked addressed | Addressed | Step 7a reverses moves in reverse order with `undoMoveAvailableToReserved` and throws `ReservationApplyException` (`500`). Test `applyFailureOnLaterLineRollsBackEarlierLines` (AC28). M2 row now reads "Superseded by cycle 2 (N3)". No waiver needed. |
| N4 | MAJOR | No test named for several ACs | Addressed for service-level mapping; HTTP evidence missing | Each AC1–AC29 appears in the traceability table, and each named test exists in the test list. HTTP-level gap for the reservation endpoint is F1. |
| N5 | MINOR | AC14 setup prerequisites unstated | Addressed | "Test Part" (id 4, 5 available) added with `addPart`; fresh `MockDataStore` in `@BeforeEach`. |
| N6 | MINOR | `@WebMvcTest` mocks unnamed; AC26 case missing | Addressed | `controllers = {PartsReservationController.class, JobController.class}` with named `@MockBean` set; `postJobsStillReturnsFeature1Statuses` (AC26); one invalid field per case. |
| N7 | MINOR | Lock file and headless Chrome on CI | Addressed | Lock file regenerated and committed; `ChromeHeadlessCI` with `--no-sandbox`. `@angular-devkit/build-angular` 17.3.17 peer `karma ^6.3.0`, satisfied by `~6.4.0`. |
| N8 | MINOR | DoD 12 vs. job status order | Addressed | Step 4 note: DoD 12 and AC13 apply to `SCHEDULED` jobs; step 3 returns `409` first. Matches spec DoD 12. |
| N9 | MINOR | "between 1 and 0" message at zero stock | Addressed | "No stock available for this part" when `quantityAvailable` is 0. |
| N10 | MINOR | Decision source cited as APPROVED entry | Addressed | Decisions file cites the REJECTED note (12:25:49Z) for Karma and Jasmine and the cap of 10. No "Approved at HG-2" wording found. |

Cycle 1 items: B1 addressed (Karma and Jasmine specified, versions match Angular 17.3). M1 and M2 completed through N1 and N3. M3, M4, M5 and m1 to m8 addressed in cycle 2; no contrary evidence found in cycle 3.

## Cycle 3 checks

| # | Check | Result |
|---|---|---|
| 1 | ADR validation order matches spec A10 | Pass. Step 1 `400` with no upper cap; step 2 job `404`; step 3 status `409`; step 4 part `404`; step 5 cap `409`; step 6 stock `409`; step 7 apply `201`. |
| 2 | Every AC1–AC29 has a named test in the ADR table | Pass for mapping. HTTP evidence gap for the reservation endpoint is F1. |
| 3 | DoD 25 and 26 covered; rollback consistent with all-or-nothing and the single lock | Pass. Steps 7a (including undo) and 7b run inside `inStockLock`. `getParts` and `getPartStock` also run inside it, so no reader sees a partial state. |
| 4 | N1–N10 addressed | Pass (see table above). |
| 5 | No new contradictions between ADR, decisions, spec and requirements | Two minor contradictions (F3, F5). Cap, status codes, `500` for apply failure, Karma and Jasmine, and the Feature 1 defect note agree across artifacts. |
| 6 | Frontend setup matches `frontend/package.json` and the Karma and Jasmine decision | Pass. `package.json` uses `^17.3.0`; the lock resolves `@angular/core` 17.3.12 and `@angular-devkit/build-angular` 17.3.17; `karma ~6.4.0` satisfies the build-angular peer. `angular.json` has no test target yet; the ADR adds it. TypeScript `~5.4.2`. |

## Findings (cycle 3)

| ID | Severity | ADR section | Problem | Why it matters | Required change |
|---|---|---|---|---|---|
| F1 | MAJOR | Backend tests, `PartsReservationControllerTest`; traceability rows AC6, AC7, AC8, AC9, AC12, AC13, AC27 | Named HTTP-level cases for the reservation endpoint cover only `400` (zero, negative or missing quantity; empty list), `500` (apply failure) and the `POST /api/jobs` regression. Every other reservation AC maps to a service-level test, which cannot check the status code or the `ApiError` body. The prose lists `409` and `404` mappings for `ConflictException` and `ResourceNotFoundException`, but no named case checks them. No case checks the `201` body or the duplicate-part `400`. | A wrong handler mapping (for example `ConflictException` to `400`) would pass every named test, yet AC6, AC7, AC8, AC9, AC12, AC13 and AC27 each state a status code and an `ApiError` body. Missed in cycle 2: N4 was closed by service-level mapping. | Add named cases to `PartsReservationControllerTest`: `validReservationReturns201WithBody` (AC6, DoD 6), `unknownJobReturns404ApiError` (AC8), `completedJobReturns409ApiError` (AC9), `duplicatePartReturns400ApiError` (AC12), `unknownPartReturns404ApiError` (AC13), `stockAndCapReturn409ApiError` (AC7, AC27). Update the traceability rows to name them. |
| F2 | MINOR | Backend tests; DoD 22 and the requirements "Feature 1 regression" metric | The ADR does not name a run of the existing Feature 1 tests as evidence. `backend/src/test/java/com/serviceforge/service/TechnicianAvailabilityServiceTest.java` exists, and `MockDataStore.jobs` changes type. DoD 22 says the existing Feature 1 tests still pass. | The regression evidence can be skipped in verification. | Name the existing `TechnicianAvailabilityServiceTest` run as DoD 22 evidence. |
| F3 | MINOR | [feature-2-decisions.md](../decisions/feature-2-decisions.md), "Decision: stock invariant per part" | It says `moveAvailableToReserved(int)` is "the only mutator used by reservations". The ADR and the decisions file's own "failed apply" section add `undoMoveAvailableToReserved`, which reservations call on rollback. | The decisions file is the on-demand memory for later phases. It should not state a narrower rule than the design. No behaviour defect. | Architect updates the wording to: reservations use `moveAvailableToReserved`, and `undoMoveAvailableToReserved` only on rollback. |
| F4 | MINOR | ADR "Frontend tests" setup, `frontend/tsconfig.spec.json` bullet | Review-process text left in the design: "(required by the test target; not named in the review)". | Artifacts describe the design, not the review history. | Remove the parenthetical. |
| F5 | MINOR | [feature-2-stocks-parts-reservation.md](../features/feature-2-stocks-parts-reservation.md), header table **Status** | Reads "Candidate — requirements revised after HG-1 rejection, awaiting HG-1 re-approval". [feature-2-approvals.md](../approvals/feature-2-approvals.md) records HG-1 APPROVED at 2026-12-14T13:03:55Z for this revision. | Two artifacts give different approval states for the same spec, and a later phase may read the stale status. | ba-agent (or the human) updates the spec status to reflect HG-1 APPROVED 13:03:55Z. The ADR and this review do not edit the spec. |

## Verdict reasoning

- N1 to N10 are all addressed. N1 is closed by the HG-1 human decision (A10), not by the architect alone.
- F1 is a new MAJOR: the reservation endpoint's status codes and `ApiError` bodies have no HTTP-level test. The architect can fix it in one pass.
- There are no BLOCKERs. Messages carry ids and quantities only, and the customer name is shown only in the UI (AC20), so no PII finding applies.
- This is cycle 3 and the loop limit is 2. Per the design-review skill, a reached cycle limit routes to a human, so the verdict is NEEDS-HUMAN even though F1 is architect-fixable.

## Handoff
**Verdict:** NEEDS-HUMAN
**Open questions for a human:**
1. Loop limit: this is cycle 3 against a limit of 2. Decide whether to send F1 back to the architect for one pass, or record a waiver. If the limit is waived, the verdict on the architect's F1 fix would be REFINE.
**Blocking findings:** None. Counts: BLOCKER 0, MAJOR 1 (F1), MINOR 4 (F2, F3, F4, F5).
