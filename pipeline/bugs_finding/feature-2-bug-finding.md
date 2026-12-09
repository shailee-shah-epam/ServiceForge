# Feature 2 — Phase 6 Bug Fix Recovery

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Stock and Job Reservations |
| **Phase** | 6 — Build and Verification recovery |
| **Agent** | bugfix-agent |
| **Inputs read** | `pipeline/verification/feature-2-verification.md`, `pipeline/features/feature-2-parts-stock.md`, `pipeline/decisions/feature-2-decisions.md`, `.github/rules/*.md`, `.claude/skills/build-code-skill/SKILL.md` |
| **Date** | 2026-12-09 |

## Confirmed failure F2-001-rerun / AC6

### Evidence

- `Feature2ControllerTest.emptyInvalidDuplicateAndNonNumericRequestsReturn400WithoutMutation` failed at line 124 before the fix.
- Reproduction command: `mvn -q -Dtest=Feature2ControllerTest test`.
- Pre-fix result: 7 tests run, 1 failure; actual JSON was `{"message":"Invalid reservation request"}` where the test expected `{"message":"Quantity must be a positive integer"}`.
- The same mismatch was confirmed in the existing Phase 6 verification report for nested missing/null quantity payloads.
- Post-fix focused result: `Feature2ControllerTest` passed with 8 tests, 0 failures, 0 errors, 0 skips.

### Root cause

`ApiExceptionHandler.handleValidation` compared each Bean Validation field path exactly to `quantity`. Spring returns nested DTO field paths such as `reservations[0].quantity`, so the exact-name comparison did not recognize the quantity constraint violation and the handler returned the generic `Invalid reservation request` message.

### Fix

Updated `ApiExceptionHandler.handleValidation` in `backend/src/main/java/com/serviceforge/controller/ApiExceptionHandler.java` to inspect the leaf field name after the final dot in the Bean Validation field path. Both a top-level `quantity` field and a nested path whose leaf is `quantity` now map to `Quantity must be a positive integer`.

No endpoint, status code, DTO shape, service behavior, or approved scope/design was changed.

### Regression test

Updated `backend/src/test/java/com/serviceforge/controller/Feature2ControllerTest.java` with `nestedMissingOrNullQuantityReturnsExactPositiveIntegerError`, covering:

- `{"reservations":[{"partId":1}]}`
- `{"reservations":[{"partId":1,"quantity":null}]}`
- exact `400` body message `Quantity must be a positive integer`
- no stock mutation

The test is nested under `POST /api/jobs/{jobId}/parts/reservations` and therefore reproduces the actual Bean Validation field path while keeping existing atomicity coverage.

### Full Maven suite result

Command: `mvn -q test` in `backend/`.

| Test suite | Tests | Failures | Errors | Skipped |
|---|---:|---:|---:|---:|
| `Feature2ControllerTest` | 8 | 0 | 0 | 0 |
| `MockDataStoreConcurrencyTest` | 1 | 0 | 0 | 0 |
| `PartReservationServiceTest` | 8 | 0 | 0 | 0 |
| `TechnicianAvailabilityServiceTest` | 3 | 0 | 0 | 0 |
| **Total** | **20** | **0** | **0** | **0** |

The full Maven command exited successfully. No systemic gap required a new project-wide rule because the implementation fix is scoped to incorrect nested validation-field matching in the Feature 2 exception handler.

## Handoff

**Verdict:** FIXED

**Open questions for a human:** None

**Blocking findings:** None
