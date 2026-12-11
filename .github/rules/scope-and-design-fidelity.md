# Rule: build exactly what the spec and approved design say — zero deviation

## Why this exists
Every later phase (simplify, review, verify, risk) assumes the code matches the approved spec, ADR, and plan. Scope creep or silent design drift invalidates all of them at once.

## The rule
- Implement only what the spec's **In scope** lists. Anything in **Out of scope** is forbidden, even if "obviously useful".
- Follow the ADR's Decision section (class names, endpoints, locking/atomicity approach) and the plan's component map. If the design looks wrong, stop and write `Verdict: BLOCKED` with the reason — do not "improve" it in code.
- If a design change is genuinely needed, it goes back through phases 2 → 3 → 4 and re-passes HG-3; it is never made inside phase 5, 6, or 7.
- **Verification (phase 6) does not change application behaviour. Review (phase 7) is read-only on source:** public endpoints, response shapes, status codes, and error messages stay identical unless the approved design explicitly requires a change.
- Do not add a dependency (database driver, auth library, UI kit) without a recorded decision under `pipeline/decisions/`.
- Rules in `.github/rules/` apply to every phase; a deviation needs an explicit HG-4 waiver written into the code review.
