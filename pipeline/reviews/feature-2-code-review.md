# Feature 2 — Code Review (initial review)

| Field | Value |
|---|---|
| **Feature** | 2 — Parts Reservation (Jira EPMINAI-6308) |
| **Phase** | 7 — Code and Test Review |
| **Agent** | review-agent (pipeline mode, performed directly due to sub-agent credit limit) |
| **Inputs read** | pipeline/features/feature-2-parts-reservation.md; pipeline/requirements/feature-2-requirements.md; pipeline/adr/feature-2-adr.md; pipeline/adr/feature-2-design-review.md; pipeline/plans/feature-2-plan.md; pipeline/verification/feature-2-verification.md; pipeline/decisions/feature-2-decisions.md; backend/src/main/java/com/serviceforge/model/{Part,PartReservation}.java; backend/src/main/java/com/serviceforge/dto/{PartLineRequest,ReservePartsRequest}.java; backend/src/main/java/com/serviceforge/service/{InvalidReservationException,PartService,PartsReservationService}.java; backend/src/main/java/com/serviceforge/controller/{PartController,PartsReservationController}.java; backend/src/main/java/com/serviceforge/config/JacksonConfig.java; backend/src/main/java/com/serviceforge/data/MockDataStore.java; backend/src/test/java/com/serviceforge/**/*.java; .github/rules/*.md; .github/skills/code-review-skill/SKILL.md |
| **Date** | 2026-12-11 |
| **Behavior classification** | Data mutation (new in-memory records + stock decrement). Per code-review-skill, this requires `NEEDS-HUMAN` and HG-4 regardless of findings. |
| **Verdict** | **NEEDS-HUMAN** (data mutation — HG-4 required) |

## Summary
Feature 2 adds a new read endpoint for parts and a write endpoint for reservations backed by an in-memory store. The code matches the ADR: a single lock in `MockDataStore` serialises checks 2-7, error mapping is controller-local (`@ExceptionHandler`), Feature 1 endpoints and tests are untouched, and the Jackson `ACCEPT_FLOAT_AS_INT` opt-out is wired through a `Jackson2ObjectMapperBuilderCustomizer` so Spring Boot's own auto-config still runs. All 40 tests pass, including a 10-round concurrency test and the Feature 1 regression suite. No new runtime dependency was added. Since the change creates and mutates state, HG-4 is mandatory.

## Rule compliance

| Rule file | Status | Note |
|---|---|---|
| `.github/rules/scope-and-design-fidelity.md` | Complied | Only the ADR's components added; no frontend edits; no new deps. |
| `.github/rules/review-severity-and-loop-limits.md` | Complied | Findings below use the required severities. |
| `.github/rules/agent-pipeline-guardrails.md` | Complied | No PII in logs or error messages (ids only); no secrets; write scope limited to backend. |
| `.github/rules/jira-and-pr-standards.md` | Deferred to Phase 8 | PR/commit standards will be checked by pr-generator-agent. |
| `.github/rules/interval-overlap-standards.md` | N-A | Feature 2 does not read `TRAVEL_BUFFER_MINUTES` or job intervals. |
| `.github/rules/handoff-and-no-fabrication.md` | Complied | Spec Artifacts section updated with real paths; verification report cites real test counts and surefire files. |

## Findings

| ID | Severity | Location (path:line) | Problem | Why it matters | Required fix |
|---|---|---|---|---|---|
| CR1 | MINOR | `backend/src/main/java/com/serviceforge/controller/PartsReservationController.java:60` | `handleValidation` returns the first field error's path verbatim (e.g. `parts[0].quantity must be greater than or equal to 1`). The same message shape already appeared in Feature 1 (`BookJobRequest` returns Spring's default 400 body), but neither is `ApiError`. The requirement says a 400 body is an `ApiError`, which this handler satisfies, but the surface message differs slightly between controllers. | Minor inconsistency, no DoD impact. | Optional: standardise the 400 message to "Invalid request body" across controllers in a future cleanup. Not a blocker. |
| CR2 | MINOR | `backend/src/test/java/com/serviceforge/controller/PartsReservationControllerTest.java:35` | `setUp` depends on the fact that `MockDataStore`'s seeded part stock is never depleted by preceding tests in the same JVM (Spring reuses the singleton). The tests use distinct `jobId`s per case and never spend seed parts past zero within the current test set, so they pass today. | If another test is added that spends all of part 3's stock, later tests could silently fail. | Optional: add an explicit per-test `@DirtiesContext` or expose a `reset()` helper. Not a blocker for this feature. |

No BLOCKER or MAJOR findings.

## Decisions challenged (the "why" review)

1. **Single lock vs per-part atomic.**
   - Decision: One `Object lock` guards all stock, jobs and reservations.
   - Alternative rejected: per-`Part` `AtomicInteger` with rollback across lines.
   - Reasoning recorded: Yes — ADR §3 Reason lists rollback complexity as the rejection cause, and §4 Impact names the forward-looking risk (a future unsynchronised method on `MockDataStore`). The design-review (DR2) also forced `nextJobId` to be synchronised to close the only gap in that reasoning. Verdict: consequential decision, reasoning is intact.
2. **Reservations as separate records, not a field on `Job`.**
   - Decision: `PartReservation` records live in a list keyed by `jobId`.
   - Alternative rejected: `List<PartReservation> reservedParts` on `Job`.
   - Reasoning recorded: Yes — requirements Q1 (confirmed under HG-1), ADR §2 Decision, and `pipeline/decisions/feature-2-decisions.md` all state the rationale (`POST /api/jobs` response shape must not change — AC16). Verdict: consequential decision, reasoning is intact.
3. **Jackson `ACCEPT_FLOAT_AS_INT` disabled globally.**
   - Decision: `JacksonConfig` publishes a `Jackson2ObjectMapperBuilderCustomizer` that disables the feature on the auto-configured mapper.
   - Alternative rejected: Per-DTO deserializer, or accepting the Jackson default (silent truncation of `1.5` → `1`).
   - Reasoning recorded: Yes — ADR Handoff explicitly confirms this with human sign-off (dated 2026-12-11), and the behaviour has a test (`PartsReservationControllerTest.fractionalQuantityReturns400`). Using `Jackson2ObjectMapperBuilderCustomizer` (rather than replacing the `ObjectMapper` bean) preserves Spring Boot's other auto-configured modules. Verdict: consequential decision, reasoning is intact.

## OWASP review

| Item | Result |
|---|---|
| A01 Broken access control | N-A for this boilerplate (no auth layer in scope per Feature 1). New endpoints expose only parts and reservation ids/quantities. |
| A03 Injection | No string-built queries; all data access is in-memory by key. Free text (`sku`, `name`) never drives logic. |
| A04 Insecure design (race conditions) | Addressed: `reserveParts` runs all checks and writes inside `synchronized (lock)`. Covered by AC15 concurrency test (10 rounds × 10 threads). |
| A05 Misconfiguration | Error bodies use the existing `ApiError` shape; no stack traces leaked. `JacksonConfig` tightens, not loosens, input handling. |
| A06 Vulnerable components | No new dependency added; `pom.xml` unchanged. |
| A08 Integrity | `@NotEmpty @Valid` on list, `@NotNull` on ids, `@Min(1)` on quantities. DTO shape is explicit — no mass-assignment risk. |
| A09 Logging | `PartReservation` has only `reservationId`, `jobId`, `partId`, `quantity`. All `ApiError` messages contain ids only. No PII in any log statement. |
| A10 SSRF | N-A. No outbound HTTP. |

## Handoff
**Verdict:** NEEDS-HUMAN
**Reason for NEEDS-HUMAN:** Feature 2 creates new `PartReservation` records and mutates `Part.quantityAvailable`. Per code-review-skill, any data creation/mutation requires `NEEDS-HUMAN` and HG-4 in pipeline mode, even when the code is otherwise correct.
**Blocking findings:** None (only two MINOR issues; no BLOCKER, MAJOR, or security finding).
