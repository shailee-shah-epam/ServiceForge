# [EPMINAI-6308] Add parts stock and job reservations
**Jira:** https://jiraeu.epam.com/browse/EPMINAI-6308 | **Feature spec:** pipeline/features/feature-2-parts-stock.md | **Branch:** EPMINAI-6308-feature-2-parts-stocks

## Summary

Dispatchers can check seeded in-memory part stock and reserve one or more parts for an existing booked job.
Reservations are atomic and concurrency-safe, so insufficient or failed batches leave stock and reservation state unchanged.
Repeated identical reservation POSTs remain idempotent and expose the same public reservation-line shape.

## What changed

| Area | Files | Change |
|---|---|---|
| Part and reservation models | `backend/src/main/java/com/serviceforge/model/Part.java`; `backend/src/main/java/com/serviceforge/model/PartReservation.java`; `backend/src/main/java/com/serviceforge/model/ReservationBatch.java` | Added seeded part and in-memory reservation data types. |
| Mock store | `backend/src/main/java/com/serviceforge/data/MockDataStore.java` | Added parts, reservation collections, canonical idempotency state, synchronized reads, and an all-or-nothing reservation operation. |
| Reservation service | `backend/src/main/java/com/serviceforge/service/PartReservationService.java` | Added constructor-injected orchestration and public DTO mapping for stock reservations. |
| REST DTOs | `backend/src/main/java/com/serviceforge/dto/ReservePartsRequest.java`; `backend/src/main/java/com/serviceforge/dto/ReservationLineRequest.java`; `backend/src/main/java/com/serviceforge/dto/ReservationBatchResponse.java`; `backend/src/main/java/com/serviceforge/dto/ReservationLineResponse.java` | Added validated request and public response contracts. |
| REST controllers and errors | `backend/src/main/java/com/serviceforge/controller/PartController.java`; `backend/src/main/java/com/serviceforge/controller/JobController.java`; `backend/src/main/java/com/serviceforge/controller/ApiExceptionHandler.java` | Added stock lookup and reservation endpoints with stable `400` and `404` `ApiError` responses. |
| Reservation exceptions | `backend/src/main/java/com/serviceforge/exception/` | Added reservation-specific bad-request and not-found exceptions. |
| Automated tests | `backend/src/test/java/com/serviceforge/controller/Feature2ControllerTest.java`; `backend/src/test/java/com/serviceforge/controller/PartControllerTest.java`; `backend/src/test/java/com/serviceforge/data/MockDataStoreConcurrencyTest.java`; `backend/src/test/java/com/serviceforge/service/PartReservationServiceTest.java` | Covered stock lookup, atomic reservation behavior, idempotency, validation, not-found cases, and concurrency. |
| Pipeline evidence | `pipeline/features/feature-2-parts-stock.md`; `pipeline/requirements/feature-2-requirements.md`; `pipeline/adr/feature-2-adr.md`; `pipeline/adr/feature-2-design-review.md`; `pipeline/plans/feature-2-plan.md`; `pipeline/verification/feature-2-verification.md`; `pipeline/reviews/feature-2-code-review.md` | Recorded the approved scope, design, implementation plan, verification, and review evidence. |

## Design & decisions

- Architecture: `pipeline/adr/feature-2-adr.md`; design review verdict **READY** in `pipeline/adr/feature-2-design-review.md`.
- State remains in `MockDataStore`, reset on application restart; no database or external inventory service was introduced.
- Reservation batches are validated and committed in one synchronized store operation, preventing oversubscription and partial writes.
- Duplicate `partId` entries are rejected; repeated identical canonical requests are idempotent.
- Feature 2 remains backend-only, with no Angular source, model, service, HTTP, or component changes.

## Testing

**Verification verdict:** PASS

| DoD item / acceptance criterion | Test | Result |
|---|---|---|
| Seeded stock lookup; AC1–AC2 | Part stock controller tests | PASS |
| Valid and insufficient mixed batches; AC3–AC5 | Reservation controller/service and atomicity tests | PASS |
| Invalid quantity/list and duplicate parts; AC6 | DTO/controller validation and regression tests | PASS |
| Retrieve reservation lines; AC7–AC8 | Reservation GET controller/service tests | PASS |
| Repeated identical POST; AC9 | Idempotency controller/service tests | PASS |
| Concurrent oversubscription and exact stock | `MockDataStoreConcurrencyTest` | PASS |
| Synthetic data and PII/secrets | Seed and fixture inspection | PASS |

Commands:
- `mvn -q test` in `backend/` — 20 tests, 0 failures, 0 errors, 0 skipped.
- `mvn -q package -DskipTests` in `backend/` — PASS.
- `npm run build` in `frontend/` — PASS.
- Live Spring Boot smoke on port 8080 — PASS for stock, reservation, idempotency, `400`/`404`, and stock-preservation behavior.

Full evidence: `pipeline/verification/feature-2-verification.md`.

## Review

**Code-review verdict:** APPROVE

No blocking findings or open human questions remain. The initial validation finding was resolved; the nested missing/null quantity regression was added and passes. No waivers are recorded.

Full evidence: `pipeline/reviews/feature-2-code-review.md`.

## Reviewers (CODEOWNERS)

| Owner | Paths |
|---|---|
| `@shailee-shah-epam` | All changed paths matched by the repository-wide `*` CODEOWNERS rule. |

## Checklist

- [x] Spec Definition of Done all PASS
- [x] No PII/secrets in diff
- [x] Rules in `.github/rules/` respected
- [x] Required prior gates recorded; conditional gates recorded when triggered
- [x] Jira ticket linked
- [ ] HG-5 approved before shipping

## Approvals

| HG-1 | APPROVED | 2026-12-09T10:50:35Z | Repeated POST requests are idempotent (confirmed by human) |
| HG-3 | APPROVED | 2026-12-09T11:06:03Z | Approved implementation of Feature 2 |
