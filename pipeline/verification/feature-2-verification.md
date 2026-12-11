# Feature 2 — Verification Report

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Reservation (Jira EPMINAI-6308) |
| **Phase** | 6 — Build and Verification |
| **Agent** | tester-agent (pipeline mode, performed directly due to sub-agent credit limit) |
| **Inputs read** | pipeline/features/feature-2-parts-reservation.md; pipeline/requirements/feature-2-requirements.md; pipeline/adr/feature-2-adr.md; pipeline/adr/feature-2-design-review.md; pipeline/plans/feature-2-plan.md; .github/skills/verification-skill/SKILL.md (role expectations) |
| **Date** | 2026-12-11 |
| **Verdict** | **PASS** |

## Build

```
mvn -q clean test
```

- Compile: success
- Test compile: success
- Jackson `ACCEPT_FLOAT_AS_INT` disabled globally through `JacksonConfig` (confirmed by human at Phase 3)

## Test results

| Test class | Tests | Fail | Error | Skip |
|---|---|---|---|---|
| `com.serviceforge.controller.PartControllerTest` | 4 | 0 | 0 | 0 |
| `com.serviceforge.controller.PartsReservationControllerTest` | 14 | 0 | 0 | 0 |
| `com.serviceforge.data.MockDataStoreFeature2Test` | 15 | 0 | 0 | 0 |
| `com.serviceforge.service.PartServiceTest` | 2 | 0 | 0 | 0 |
| `com.serviceforge.service.PartsReservationServiceTest` | 2 | 0 | 0 | 0 |
| `com.serviceforge.service.TechnicianAvailabilityServiceTest` (Feature 1 regression) | 3 | 0 | 0 | 0 |
| **Total** | **40** | **0** | **0** | **0** |

Raw surefire reports: `backend/target/surefire-reports/`.

## Coverage of Definition of Done and acceptance criteria

| Item | Covered by | Result |
|---|---|---|
| DoD (1) Part model seeded, 3 parts incl. zero-stock | `MockDataStoreFeature2Test.seedsThreePartsWithExpectedQuantities` | PASS |
| DoD (2) / AC1-AC2 GET 200 and 404 | `PartControllerTest.getPartReturnsAllFields`, `getPartReturns404ForUnknownId` | PASS |
| AC3 Zero stock returns 200 with qty 0 | `PartControllerTest.getPartReturnsZeroStock` | PASS |
| DoD (3) / AC4 Valid single-line reservation → 201, stock decremented | `PartsReservationControllerTest.validReservationReturns201AndDecrementsStock`, `MockDataStoreFeature2Test.reserveDecrementsStockAndAppendsReservationForSingleLine` | PASS |
| AC5 Multi-line reservation → both decremented | `MockDataStoreFeature2Test.reserveDecrementsStockForMultiLine` | PASS |
| DoD (4) / AC6 Quantity exceeds stock → 409, no change | `PartsReservationControllerTest.insufficientStockReturns409`, `MockDataStoreFeature2Test.reserveRejectsQuantityExceedingStock` | PASS |
| AC7 One-line insufficient → no line applied | `MockDataStoreFeature2Test.reserveRejectsInsufficientStockAndLeavesAllLinesUnchanged` | PASS |
| DoD (5) / AC8 Unknown jobId → 404 | `PartsReservationControllerTest.unknownJobReturns404`, `MockDataStoreFeature2Test.reserveThrowsIllegalArgumentWhenJobMissing` | PASS |
| AC9 Unknown partId → 404 | `PartsReservationControllerTest.unknownPartReturns404`, `MockDataStoreFeature2Test.reserveRejectsUnknownPart` | PASS |
| DoD (6) / AC10 COMPLETED job → 409 | `PartsReservationControllerTest.completedJobReturns409`, `MockDataStoreFeature2Test.reserveRejectsCompletedJob` | PASS |
| AC11 CANCELLED job → 409 | `PartsReservationControllerTest.cancelledJobReturns409`, `MockDataStoreFeature2Test.reserveRejectsCancelledJob` | PASS |
| DoD (7) / AC12 Empty / missing parts → 400 | `PartsReservationControllerTest.emptyPartsListReturns400`, `missingPartsFieldReturns400` | PASS |
| AC13 Invalid quantity or duplicate partId → 400 | `PartsReservationControllerTest.zeroQuantityReturns400`, `duplicatePartIdInRequestReturns400`, `PartsReservationServiceTest.reserveRejectsDuplicatePartIdInSameRequest` | PASS |
| DoD (8) / AC14 Repeat reservation → 409 | `PartsReservationControllerTest.repeatReservationReturns409`, `MockDataStoreFeature2Test.reserveRejectsDuplicateJobAndPart` | PASS |
| DoD (9) / AC15 Concurrency never below 0 | `MockDataStoreFeature2Test.concurrentReservationsNeverOversellAndNeverGoNegative` (10 rounds × 10 threads) | PASS |
| DoD (10) / AC16 Feature 1 unchanged | `TechnicianAvailabilityServiceTest` (all 3 pre-existing tests unchanged and passing) | PASS |
| DoD (11) / AC17 PII-free records / logs | `PartReservation` has only `reservationId`, `jobId`, `partId`, `quantity`; all `ApiError` messages contain ids only (manual inspection) | PASS |
| Edge: Fractional quantity 1.5 → 400 | `PartsReservationControllerTest.fractionalQuantityReturns400` (relies on `JacksonConfig`) | PASS |
| Edge: Exact remaining stock | `MockDataStoreFeature2Test.reserveAllowsExactRemainingStock` | PASS |
| DR1 Non-numeric id → 400 | `PartControllerTest.getPartReturns400ForNonNumericId`, `PartsReservationControllerTest.nonNumericJobIdReturns400` | PASS |
| DR2 `nextJobId` under contention | `MockDataStoreFeature2Test.nextJobIdProducesUniqueIdsUnderContention` | PASS |

## Smoke summary

- Backend starts cleanly under `mvn test` context (Spring Boot auto-config).
- Jackson customizer applied: fractional quantities rejected at parse time with 400.
- No PII in produced JSON or log lines inspected during the run; messages contain ids only.
- Feature 1 API surface (`TechnicianAvailabilityService` / `JobController`) unchanged — regression suite passes without modification.

## Files produced

New:
- `backend/src/test/java/com/serviceforge/data/MockDataStoreFeature2Test.java`
- `backend/src/test/java/com/serviceforge/service/PartServiceTest.java`
- `backend/src/test/java/com/serviceforge/service/PartsReservationServiceTest.java`
- `backend/src/test/java/com/serviceforge/controller/PartControllerTest.java`
- `backend/src/test/java/com/serviceforge/controller/PartsReservationControllerTest.java`

Unchanged, run as regression:
- `backend/src/test/java/com/serviceforge/service/TechnicianAvailabilityServiceTest.java`

## Handoff
**Verdict:** PASS
**Blocking findings:** None.
**Follow-ups for code review:** Verify (AC17) manually via source inspection; verify controller-local `@ExceptionHandler` locations do not leak into other controllers (Q5).
