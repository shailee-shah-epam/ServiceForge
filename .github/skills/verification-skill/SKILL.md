---
name: verification-skill
description: Use to build and deploy the application locally, write and run tests against the Definition of Done and acceptance criteria, smoke-test the application, and check feature completeness and UX alignment (Phase 6, after implementation and before review). Primary skill of tester-agent.
---

# Build + Verification Skill

In standalone mode, verify the supplied implementation against the available spec or acceptance criteria without waiting for a phase handoff. Use an existing plan when available; identify missing plan or requirements evidence in the report rather than inventing it. Essential testable expectations and an implementation are still required. Label the report standalone. In pipeline mode, all phase prerequisites and routing in `pipeline/orchestration.md` apply.

## Order of work
0. **Branch verification** — in pipeline mode, use the actual branch selected under `.github/rules/jira-and-pr-standards.md`, not a derived default name. Compare it with the tracker branch when nonempty, or the developer's returned branch when the tracker field is empty. Verify the local checkout and the same branch on the configured GitHub remote (for example, `git branch --show-current` and `git ls-remote --heads origin <selected-branch>`); do not require uncommitted implementation changes to be pushed. Verify the required feature artifacts and recorded approval evidence are present and that the branch-context handoff was performed. Record selected and observed names, commands, and context evidence. A confirmed branch mismatch or missing remote branch is FAIL; unavailable remote access, conflicting tracker identity, or insufficient branch or context evidence is BLOCKED. In standalone mode, perform this check when branch context is provided, otherwise report it as not verified without inventing evidence.
1. **Build** — `cd backend && mvn -q package -DskipTests`; `cd frontend && npm install && npm run build`. A build failure is a FAIL with the exact error.
2. **Write tests** — one test per available Definition-of-Done item and acceptance criterion (`pipeline/requirements/feature-N-requirements.md`), plus every edge case, following the plan's §6 when available. Backend: JUnit under `backend/src/test/java/...` mirroring package layout. Concurrency edge cases get a real multi-thread test. Never soften a check to make it pass.
3. **Run tests** — `cd backend && mvn -q test`. Existing tests must still pass (regression).
4. **Deploy & smoke-test** — start `mvn spring-boot:run` in the background, wait for port 8080, run the plan's §7 requests when available or smoke-test the supplied scope against real endpoints, check status codes and `ApiError` bodies, then stop the process. Use synthetic data only.
5. **UX alignment** (frontend in scope only) — build passes, the component calls only the service, error states from the API are shown to the user, labels match the spec's wording. If the frontend is out of scope, state "N/A — spec excludes UI".
6. **Completeness** — trace table: every DoD item and AC → test name → result → smoke result.

## Report: `pipeline/verification/feature-N-verification.md`
Header; **Environment & commands run** (with results); **Branch verification** (selected and observed local/remote branch and context-handoff evidence, or reason not verified); **Traceability table** (`DoD/AC | test | result | smoke`); **Failures** (each names the DoD/AC item, expected vs actual, suspected cause — never "test 3 failed"); **Vague DoD items** you could not test; **UX alignment**; Handoff `Verdict: PASS | FAIL | BLOCKED`.

For every verification rerun, preserve previous attempts and append a clearly identified attempt with its evidence, commands and results. The handoff must identify the latest verdict and all test paths across attempts.

## Routing
In pipeline mode, a confirmed `FAIL` returns to the orchestrator with every failing DoD/AC item and evidence. The orchestrator routes the findings to `bugfix-agent`; after all confirmed failures are fixed and recorded in `pipeline/bugs_finding/feature-N-bug-finding.md`, it reopens Phase 6 and sends the work back to `tester-agent`. Verification must pass before Phase 7 review. Use `BLOCKED` for unavailable infrastructure, an untestable DoD item, or a failure requiring a scope/design decision. In standalone mode, return failures to the user without invoking another agent.
