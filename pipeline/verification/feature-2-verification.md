# Feature 2 - Verification Report

| Field | Value |
|---|---|
| **Feature** | 2 - Parts Stock Check and Job Parts Reservation (EPMINAI-6308) |
| **Phase** | 6 - Build and Verification (pipeline mode, orchestrator-invoked after the F-01 fix) |
| **Agent** | tester-agent |
| **Branch** | EPMINAI-6308-feature-2-stocks-parts-resevation (checked out; not switched, committed or pushed) |
| **Date** | 2026-12-14 |
| **Latest attempt** | 2 (attempt 1 is superseded; see Attempt history) |

## Verdict

**Verdict: PASS** (attempt 2)

PASS conditions met: all 45 backend tests pass; all 19 frontend specs pass; frontend build and backend package succeed; Feature 1 regression passes (DoD 22); every AC1-AC29 and DoD 1-26 maps to a passing named test; the F-01 regression test `nullPartsEntryReturns400` passes.

## Branch verification

| Item | Selected | Observed |
|---|---|---|
| Local checkout | EPMINAI-6308-feature-2-stocks-parts-resevation | EPMINAI-6308-feature-2-stocks-parts-resevation (`git branch --show-current`) |
| GitHub remote | EPMINAI-6308-feature-2-stocks-parts-resevation | `git ls-remote --heads origin` returns `refs/heads/EPMINAI-6308-feature-2-stocks-parts-resevation` at 9aa9205d98cea8932f1ff26b3f0a27d648a33620 |
| Local vs remote | n/a | Local HEAD 17d4d1a: 1 commit ahead, 0 behind `origin/EPMINAI-6308-feature-2-stocks-parts-resevation` (`git rev-list --left-right --count`). 69 paths are uncommitted; not pushed; not a blocker under the verification skill. |

No branch mismatch.

## Environment

| Item | Observed value |
|---|---|
| OS | Windows 10 |
| Java | 17 (Eclipse Adoptium) |
| Maven | 3.9.16 (`C:\Users\ShaileeShah\.m2\wrapper\dists\apache-maven-3.9.16-bin\4200fbc6\apache-maven-3.9.16\bin\mvn.cmd`) |
| Node.js / npm | v24.21.0 / 11.19.0 |
| Chrome | Chrome Headless 159 (found through `frontend/karma.conf.js`) |
| Karma | karma-jasmine, karma-chrome-launcher, Angular karma builder |

## Commands and results

| Check | Command (working directory) | Result |
|---|---|---|
| Branch | `git branch --show-current` (repo root) | Matches the requested branch |
| Remote branch | `git ls-remote --heads origin <branch>` (repo root) | Present, exit 0 |
| Backend tests | `mvn test` (`backend/`, Maven 3.9.16) | BUILD SUCCESS; Tests run: 45, Failures: 0, Errors: 0, Skipped: 0 |
| Frontend tests | `npx ng test --watch=false --browsers=ChromeHeadless` (`frontend/`) | TOTAL: 19 SUCCESS |
| Frontend build | `npx ng build` (`frontend/`) | Exit 0; build succeeded |
| Backend package | `mvn -q -DskipTests package` (`backend/`) | Exit 0; success |

Logs: the backend and frontend test logs and the build logs were written to the user temp directory during this run.

## Test counts

### Backend: 45 run, 0 failures, 0 errors, 0 skipped

| Class | Run | Result |
|---|---|---|
| controller.PartsControllerTest | 4 | PASS |
| controller.PartsReservationControllerTest | 16 | PASS |
| controller.TechnicianControllerRegressionTest | 1 | PASS |
| service.PartServiceTest | 5 | PASS |
| service.PartsReservationServiceTest | 16 | PASS |
| service.TechnicianAvailabilityServiceTest (Feature 1, unchanged) | 3 | PASS |

Per-method results were read from the Surefire XML written by this run. All 45 are PASS.

### Frontend: 19 of 19 SUCCESS

| Spec file | Specs | Result |
|---|---|---|
| services/parts.service.spec.ts | 4 | PASS |
| parts-inventory/parts-inventory.component.spec.ts | 7 | PASS |
| parts-inventory/parts-reservation-form.component.spec.ts | 8 | PASS |

## F-01 fix result

`controller.PartsReservationControllerTest.nullPartsEntryReturns400`: **PASS**. The test posts `{"parts":[null]}` and asserts status `400` with the `ApiError` message `parts[0] entry is required`. This covers review finding F-01 and spec A10 step 1.

## Feature 1 regression (DoD 22): PASS

- `service.TechnicianAvailabilityServiceTest` (unchanged, 3 of 3): `booksAJobForAnAvailableTechnician`, `rejectsABookingAtAnIdenticalStartTimeAsAnExistingJob`, `throwsForAnUnknownTechnician`.
- `controller.TechnicianControllerRegressionTest.getTechniciansAndJobsKeepFeature1Statuses`: PASS.
- `controller.PartsReservationControllerTest.postJobsStillReturnsFeature1Statuses`: PASS.

## Builds

- Frontend `npx ng build`: succeeded (exit 0).
- Backend `mvn -q -DskipTests package`: succeeded (exit 0).

## Traceability: DoD 1-26

| DoD | Item | Named test(s) | Result |
|---|---|---|---|
| 1 | GET /api/parts returns seeded parts | PartsControllerTest.getPartsReturns200WithSeededParts | PASS |
| 2 | Parts seeded at startup | PartServiceTest.seedsThreePartsAtStartup | PASS |
| 3 | Search by name or SKU, case-insensitive | PartServiceTest.searchMatchesNameOrSkuCaseInsensitively; PartServiceTest.blankSearchReturnsAllParts; PartsControllerTest.getPartsPassesSearchToService; parts.service.spec.ts: getParts sends the trimmed search text | PASS |
| 4 | Stock endpoint returns Available and Reserved | PartsControllerTest.getPartStockReturns200WithBody; PartServiceTest.partStockReturnsAvailableAndReserved | PASS |
| 5 | Unknown part stock returns 404 ApiError | PartsControllerTest.unknownPartStockReturns404ApiError; PartServiceTest.unknownPartStockThrowsNotFound | PASS |
| 6 | Reservation returns 201 and moves stock | PartsReservationServiceTest.reservesAllLinesWhenStockAllows; PartsReservationControllerTest.validReservationReturns201WithBody | PASS |
| 7 | Any short line returns 409, no partial change | PartsReservationServiceTest.insufficientLineLeavesAllPartsUnchanged; PartsReservationControllerTest.stockAndCapReturn409ApiError | PASS |
| 8 | Unknown job returns 404, no change | PartsReservationServiceTest.unknownJobThrowsNotFound; PartsReservationControllerTest.unknownJobReturns404ApiError; PartsReservationServiceTest.lineAboveCapWithUnknownJobReturns404 | PASS |
| 9 | Non-SCHEDULED job returns 409 (status before cap) | PartsReservationServiceTest.completedAndCancelledJobsAreConflict; PartsReservationControllerTest.completedJobReturns409ApiError; PartsReservationServiceTest.lineAboveCapWithCompletedJobIsConflict | PASS |
| 10 | Zero, negative or missing quantity returns 400; strict integer rule | PartsReservationControllerTest.zeroNegativeOrMissingQuantityReturns400; fractionalQuantityReturns400; fractionalPartIdReturns400; stringQuantityReturns400; nonIntegerOrOutOfRangeQuantityReturns400 | PASS |
| 11 | Empty list, duplicate part, or null entry returns 400 | PartsReservationControllerTest.emptyPartsListReturns400; duplicatePartReturns400ApiError; nullPartsEntryReturns400 (F-01); PartsReservationServiceTest.duplicatePartIdIsRejectedBeforeLookups | PASS |
| 12 | Unknown part in reservation returns 404 | PartsReservationServiceTest.unknownPartThrowsNotFound; PartsReservationControllerTest.unknownPartReturns404ApiError; PartsReservationServiceTest.lineAboveCapWithUnknownPartReturns404 | PASS |
| 13 | Concurrent requests never over-reserve | PartsReservationServiceTest.tenConcurrentRequestsForFiveUnitsReserveExactlyFive (run once in this attempt) | PASS |
| 14 | Inventory lists name, SKU, availability | parts-inventory spec: lists name, SKU and availability and shows loading | PASS |
| 15 | Search filters list | parts-inventory spec: filters by name or SKU; ignores a late response for an older search term | PASS |
| 16 | Selected part stock from backend | parts-inventory spec: fetches and shows the stock of the selected part; clears the previous part's stock when another part is selected | PASS |
| 17 | Form shows job ID and booking details | parts-reservation-form spec: shows job ID, customer, start and end | PASS |
| 18 | Client validation: non-positive, above stock, above 10 | parts-reservation-form spec: blocks quantity 0, negative, 11 and above stock without a request; shows no-stock message when quantityAvailable is 0 | PASS |
| 19 | Confirmation on success, backend message on failure | parts-reservation-form spec: shows confirmation and emits reserved on 201; shows the ApiError message for 400, 404 and 409; parts.service spec: reserveParts posts to the job route with the request body | PASS |
| 20 | Stock refreshes after success | parts-inventory spec: refreshes stock after reserved | PASS |
| 21 | Loading and error states | parts-reservation-form spec: disables submit and shows loading while in flight; parts-inventory spec: shows error state and clears stock on failure | PASS |
| 22 | Feature 1 behaviour unchanged | TechnicianAvailabilityServiceTest (3 cases); TechnicianControllerRegressionTest.getTechniciansAndJobsKeepFeature1Statuses; PartsReservationControllerTest.postJobsStillReturnsFeature1Statuses | PASS |
| 23 | Reservation does not change job or calendar | PartsReservationServiceTest.jobFieldsUnchangedAfterReservation | PASS |
| 24 | Backend and frontend tests cover the listed scenarios | Suite level: 45 of 45 backend, 19 of 19 frontend, with the named tests above | PASS |
| 25 | Line above 10 returns 409; exactly 10 is valid | PartsReservationServiceTest.lineAboveCapIsConflictBeforeStock; PartsReservationServiceTest.exactlyTenUnitsAgainstTenAvailableSucceeds; PartsReservationControllerTest.stockAndCapReturn409ApiError | PASS |
| 26 | Apply failure on a later line: no change, 500 ApiError | PartsReservationServiceTest.applyFailureOnLaterLineRollsBackEarlierLines; PartsReservationControllerTest.applyFailureReturns500ApiError | PASS |

DoD 1-26: 26 of 26 have a passing named test. None is NOT RUN or NO TEST.

## Traceability: AC1-AC29

| AC | Named test(s) | Result |
|---|---|---|
| AC1 | PartsControllerTest.getPartsReturns200WithSeededParts | PASS |
| AC2 | PartServiceTest.seedsThreePartsAtStartup | PASS |
| AC3 | PartServiceTest.searchMatchesNameOrSkuCaseInsensitively | PASS |
| AC4 | PartsControllerTest.getPartStockReturns200WithBody | PASS |
| AC5 | PartsControllerTest.unknownPartStockReturns404ApiError; PartServiceTest.unknownPartStockThrowsNotFound | PASS |
| AC6 | PartsReservationServiceTest.reservesAllLinesWhenStockAllows; PartsReservationControllerTest.validReservationReturns201WithBody | PASS |
| AC7 | PartsReservationServiceTest.insufficientLineLeavesAllPartsUnchanged; PartsReservationControllerTest.stockAndCapReturn409ApiError (stock case) | PASS |
| AC8 | PartsReservationServiceTest.unknownJobThrowsNotFound; PartsReservationControllerTest.unknownJobReturns404ApiError | PASS |
| AC9 | PartsReservationServiceTest.completedAndCancelledJobsAreConflict; PartsReservationControllerTest.completedJobReturns409ApiError | PASS |
| AC10 | PartsReservationControllerTest.zeroNegativeOrMissingQuantityReturns400; fractionalQuantityReturns400; fractionalPartIdReturns400; stringQuantityReturns400; nonIntegerOrOutOfRangeQuantityReturns400 | PASS (see Known gaps, OQ-A) |
| AC11 | PartsReservationControllerTest.emptyPartsListReturns400 | PASS |
| AC12 | PartsReservationServiceTest.duplicatePartIdIsRejectedBeforeLookups; PartsReservationControllerTest.duplicatePartReturns400ApiError | PASS |
| AC13 | PartsReservationServiceTest.unknownPartThrowsNotFound; PartsReservationControllerTest.unknownPartReturns404ApiError | PASS |
| AC14 | PartsReservationServiceTest.tenConcurrentRequestsForFiveUnitsReserveExactlyFive | PASS |
| AC15 | PartsReservationServiceTest.repeatReservationIsAdditive | PASS |
| AC16 | PartsReservationServiceTest.jobFieldsUnchangedAfterReservation | PASS |
| AC17 | parts-inventory spec: lists name, SKU and availability and shows loading | PASS |
| AC18 | parts-inventory spec: filters by name or SKU; ignores a late response for an older search term | PASS |
| AC19 | parts-inventory spec: fetches and shows the stock of the selected part | PASS |
| AC20 | parts-reservation-form spec: shows job ID, customer, start and end | PASS |
| AC21 | parts-reservation-form spec: blocks quantity 0, negative, 11 and above stock without a request; shows no-stock message when quantityAvailable is 0 | PASS |
| AC22 | parts-reservation-form spec: disables submit and shows loading while in flight | PASS |
| AC23 | parts-reservation-form spec: shows confirmation and emits reserved on 201; parts-inventory spec: refreshes stock after reserved | PASS |
| AC24 | parts-reservation-form spec: shows the ApiError message for 400, 404 and 409 | PASS |
| AC25 | parts-inventory spec: shows error state and clears stock on failure | PASS |
| AC26 | PartsReservationControllerTest.postJobsStillReturnsFeature1Statuses; TechnicianAvailabilityServiceTest (unchanged) | PASS |
| AC27 | PartsReservationServiceTest.lineAboveCapIsConflictBeforeStock; PartsReservationControllerTest.stockAndCapReturn409ApiError (cap case) | PASS |
| AC28 | PartsReservationServiceTest.applyFailureOnLaterLineRollsBackEarlierLines; PartsReservationControllerTest.applyFailureReturns500ApiError | PASS |
| AC29 | PartsReservationServiceTest.exactlyTenUnitsAgainstTenAvailableSucceeds | PASS |

AC1-AC29: 29 of 29 have a passing named test. None is NOT RUN or NO TEST.

## Failures

None. No backend test failed or errored. No frontend spec failed. Both builds succeeded.

## Approved deviations (from pipeline/decisions/feature-2-decisions.md)

- `frontend/karma.conf.js` lists `@angular-devkit/build-angular` in `frameworks` and sets a `CHROME_BIN` fallback. Confirmed by human.
- `frontend/karma.conf.js` keeps `require('@angular-devkit/build-angular/plugins/karma')`. Human decision: keep. Caveat: the HG-4 REJECTED row in pipeline/approvals/feature-2-approvals.md says this line was not yet decided; the decisions file is the later record of the keep decision, so it is reported as approved here.
- Local Karma default browser is ChromeHeadless; CI selects ChromeHeadlessCI with `--browsers` (HG-4 rejection note). This run used `--browsers=ChromeHeadless`.
- Strict-integer rule scope for AC10: confirmed by human.
- Working-tree hygiene: unrelated files are excluded from the feature commit (confirmed by human). The 69 uncommitted paths were not evaluated.

## Known gaps (not verdict-blocking)

- Smoke test (verification-skill step 4): not run. The requested steps did not include starting the app or sending the plan section 7 requests.
- UX alignment (verification-skill step 5): covered only by the frontend build and component specs; not reviewed separately.
- Review findings F-03 to F-09: approved as known items and deferred at HG-4. Not verified by this run.
- OQ-A (requirements gap): AC10 covers only zero, negative or missing quantity. The strict-integer tests are mapped to AC10 as the nearest existing AC and pass.
- The concurrency test (DoD 13, AC14) ran once in this attempt. Attempt 1 recorded 3 of 3 stable runs.

## Attempt history

### Attempt 1 (superseded)

- Verdict: PASS. Backend 44 tests (PartsControllerTest 4, PartsReservationControllerTest 15, TechnicianControllerRegressionTest 1, PartServiceTest 5, PartsReservationServiceTest 16, TechnicianAvailabilityServiceTest 3). Frontend 19 of 19. Both builds passed.
- Superseded because the Phase 7 review (NEEDS-HUMAN) found F-01 (a JSON null element in `parts` returned 500, not 400), and HG-4 was rejected to fix it. Attempt 1 did not cover F-01.
- Attempt 1 findings F-1 (Karma configuration) and F-2 (working-tree hygiene) are addressed in the Approved deviations section above.

### Attempt 2 (current)

- Verdict: PASS. Backend 45 tests (adds `nullPartsEntryReturns400`), frontend 19 of 19, both builds passed, F-01 regression passes.

## Handoff

**Verdict:** PASS
**Attempt:** 2

**Test paths (cumulative across attempts):**
- backend/src/test/java/com/serviceforge/service/PartServiceTest.java
- backend/src/test/java/com/serviceforge/service/PartsReservationServiceTest.java
- backend/src/test/java/com/serviceforge/controller/PartsControllerTest.java
- backend/src/test/java/com/serviceforge/controller/PartsReservationControllerTest.java
- backend/src/test/java/com/serviceforge/controller/TechnicianControllerRegressionTest.java
- backend/src/test/java/com/serviceforge/service/TechnicianAvailabilityServiceTest.java (Feature 1, unchanged)
- frontend/src/app/services/parts.service.spec.ts
- frontend/src/app/parts-inventory/parts-inventory.component.spec.ts
- frontend/src/app/parts-inventory/parts-reservation-form.component.spec.ts