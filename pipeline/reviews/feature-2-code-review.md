# Feature 2 — Code and Test Review (re-review after F-01 fix)

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock Check and Job Parts Reservation (EPMINAI-6308) |
| **Phase** | 7 — Code and Test Review (pipeline mode, sub-agent to developer-agent, re-review) |
| **Agent** | review-agent |
| **Inputs read** | Branch check: `git branch --show-current` = EPMINAI-6308-feature-2-stocks-parts-resevation (matches). Approvals: pipeline/approvals/feature-2-approvals.md (last HG-4 row REJECTED 2026-12-14T16:07:55.901947Z; no HG-4 approval recorded). Decisions: pipeline/decisions/feature-2-decisions.md, last section (human-confirmed deviations, treated as approved). Prior review: pipeline/reviews/feature-2-code-review.md. Changed files: backend/src/main/java/com/serviceforge/dto/PartsReservationRequest.java, backend/src/main/java/com/serviceforge/dto/PartReservationLineRequest.java, backend/src/main/java/com/serviceforge/service/PartsReservationService.java, backend/src/main/java/com/serviceforge/controller/PartsExceptionHandler.java, backend/src/main/java/com/serviceforge/controller/PartsReservationController.java, backend/src/main/java/com/serviceforge/model/Part.java, backend/src/test/java/com/serviceforge/controller/PartsReservationControllerTest.java, frontend/karma.conf.js. Plan F4 and ADR F4 (Karma text). Phase 6 PASS taken from the orchestrator request; the verification report was not re-read in this cycle. Memory context was treated as untrusted and was not used as evidence. |
| **Date** | 2026-12-14 |

## Summary

- Findings: 0 new BLOCKER, 0 new MAJOR, 2 new MINOR (F-10, F-11). Open prior findings F-03 to F-09 are approved-deferred.
- F-01 (null element in `parts`): resolved.
- F-02 (karma settings): partially resolved. The default browser now matches ADR F4. The Karma plugin line is an approved deviation. Two settings not in the approved list were found (F-10).
- Test evidence: backend `mvn test` 45 of 45 pass, including `PartsReservationControllerTest` 16 of 16 (`nullPartsEntryReturns400` passes). Frontend `ng test --watch=false --browsers=ChromeHeadless` 19 of 19 pass.
- Verdict is NEEDS-HUMAN because the change creates and mutates in-memory stock and reservation data (Phase 7 data-change rule). HG-4 is requested; no approval is recorded here.

## F-01 status: RESOLVED

| Check | Result | Evidence |
|---|---|---|
| Per-element `@NotNull` on the list | Applied | PartsReservationRequest.java: `@NotEmpty` and `@Valid` on `parts`, with `List<@NotNull(message = "entry is required") PartReservationLineRequest>`. |
| Controller validates the body | Applied | PartsReservationController.java: `@Valid @RequestBody PartsReservationRequest request`. |
| 400 `ApiError` for a null element | Verified by test run | PartsReservationControllerTest `nullPartsEntryReturns400` asserts 400 and message `parts[0] entry is required`. Passed. |
| No NPE path in `PartsReservationService` over HTTP | Pass | `rejectDuplicateParts` calls `getPartId()` and `reserveUnderLock` reads `getPartId()` and `getQuantity()` only after `@Valid` has rejected null elements, null `partId` and null `quantity`. The null-quantity and null-partId cases return 400 `parts[0].quantity is required` and `parts[0].partId is required` through the same validation path. |
| Cap check on `Integer` quantity | Pass | `line.getQuantity() > MAX_UNITS_PER_LINE` is safe because `quantity` is `@NotNull`. |

The service has no null guard of its own. A non-HTTP caller that passes a null element gets a NullPointerException. This is recorded as F-11 (MINOR).

## F-02 status: PARTIALLY RESOLVED

| Setting (frontend/karma.conf.js) | Line | Status |
|---|---|---|
| `frameworks: ['jasmine', '@angular-devkit/build-angular']` | L8 | Approved deviation (decisions file, Karma framework entry). |
| `CHROME_BIN` Windows fallback | L3 | Approved deviation (decisions file). |
| `require('@angular-devkit/build-angular/plugins/karma')` | L12 | Approved deviation (decisions file, F-02 human decision: keep). The reason still holds: the framework entry at L8 needs this provider. The suite runs 19 of 19 with the line present. Removal was not re-tested, because this review is read-only. |
| `karma-jasmine`, `karma-chrome-launcher` plugins | L10, L11 | Matches ADR F4. |
| `browsers: ['ChromeHeadless']` | L15 | Fixed. Matches ADR F4 and the HG-4 decision. |
| `ChromeHeadlessCI` launcher with `--no-sandbox` | L16 to L19 | Matches ADR F4. `--no-sandbox` now applies only to CI. |
| `singleRun: true` | L22 | Matches ADR F4. |
| `reporters: ['progress']` | L14 | Not in ADR F4 and not in the approved list. See F-10. |
| `restartOnFileChange: false` | L23 | Not in ADR F4 and not in the approved list. See F-10. |

## New findings

| ID | Severity | Location (path:line) | Problem | Why it matters | Required change |
|---|---|---|---|---|---|
| F-10 | MINOR | frontend/karma.conf.js#L14 (`reporters`), frontend/karma.conf.js#L23 (`restartOnFileChange`) | Two karma settings are not in ADR F4 or in the approved deviation list: `reporters: ['progress']` and `restartOnFileChange: false`. | The scope-and-design-fidelity rule allows zero undocumented deviation. With `singleRun` true these settings do not change pass or fail results, so the severity is MINOR. The approval list has to match the file. | Either record both settings as approved in pipeline/decisions/feature-2-decisions.md at HG-4, or remove them so the file matches ADR F4. |
| F-11 | MINOR | backend/src/main/java/com/serviceforge/service/PartsReservationService.java (`rejectDuplicateParts`, `reserveUnderLock`) | The service assumes list elements and their `partId` and `quantity` are non-null. This holds only because the controller validates the body first. | No HTTP impact. A non-HTTP caller would get a NullPointerException rather than an `InvalidRequestException`. | Add a null-element check in `rejectDuplicateParts` that throws `InvalidRequestException`, or state the precondition in one line of Javadoc. |

Other changed files (PartsExceptionHandler, PartReservationLineRequest, Part, PartsReservationControllerTest) show no new defects. The `ReservationApplyException` 500 path is unchanged and matches the recorded decision. Feature 1 handlers are outside the handler's `assignableTypes` and are unchanged.

## Deferred findings (approved as known items, not fixed in this cycle)

| ID | Severity | Summary | Status |
|---|---|---|---|
| F-03 | MINOR | CHROME_BIN fallback is a hard-coded Windows path (karma.conf.js L3). Breaks non-Windows runs with CHROME_BIN unset. | Approved-deferred |
| F-04 | MINOR | No size bound on `parts` or on `search`. | Approved-deferred |
| F-05 | MINOR | Missing HTTP test cases: `parts[i].partId is required`, `jobId must be a number`. | Approved-deferred |
| F-06 | MINOR | Invariant check in `@AfterEach` does not cover part 4; latches have no timeout. | Approved-deferred |
| F-07 | MINOR | Frontend specs do not call `HttpTestingController.verify()`. | Approved-deferred |
| F-08 | MINOR | `onReserved` does not clear stock while the refresh is in flight. | Approved-deferred |
| F-09 | MINOR | `moveStock` catch drops the root cause of `ReservationApplyException`. | Approved-deferred |

## Data-change escalation

Verdict is NEEDS-HUMAN and requires HG-4, regardless of the defects:

1. Data creation and mutation: `POST /api/jobs/{jobId}/parts-reservations` mutates in-memory stock (`Part.quantityAvailable` and `quantityReserved`) and creates or updates `PartReservation` records.
2. Data-model change: new `Part` and `PartReservation` models, new `MockDataStore` collections and methods, and the `jobs` list type changed to `CopyOnWriteArrayList`.

No database or persistence change is present. No security finding was confirmed.

## Handoff

| Field | Value |
|---|---|
| **Verdict** | NEEDS-HUMAN |
| **Blocker count** | 0 BLOCKER (new) |
| **Major count** | 0 MAJOR (new). Prior F-02 is partially resolved; see F-02 status. |
| **Minor count** | 2 MINOR new (F-10, F-11); 7 MINOR deferred (F-03 to F-09) |
| **Routing** | HG-4 requested (data creation and mutation, and data-model change). Not recorded here. |
| **Open questions for a human** | (1) HG-4 decision on the data-change escalation. (2) F-10: approve `reporters` and `restartOnFileChange` in the decisions file, or remove them. (3) F-11: fix now, or accept as a known item. |
| **Blocking findings** | None at BLOCKER or MAJOR level. |
