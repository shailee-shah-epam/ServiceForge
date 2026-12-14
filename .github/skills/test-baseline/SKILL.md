---
name: test-baseline
description: Test pyramid audit, snapshotting only what passes today, gap scenarios, and locking regression-baseline.md immutable.
---
# Test baseline (Phase 4, second half)

1. **Audit the pyramid** (`document/test-audit.md`): count unit/integration/e2e from `raw/inventory.json`; **verify coverage against the code graph** (which graph nodes are reachable from some test), NOT a coverage report someone pasted. State the method.
2. **Snapshot only what passes today.** Run the existing suite via the stack's command if it can run; record pass/fail/not-runnable per test with output evidence. A failing legacy test is NOT part of the parity floor - list it under `Known failing`.
3. **Add gap scenarios** for entry points/ACs with no passing test: `Given/When/Then` derived from the catalog ACs, tagged `[GAP]`, each naming the AC id and the legacy lines it characterises. Never assert behaviour that no code shows.
4. **Flag reusable fixtures** for migration.
5. **Lock:** `document/regression-baseline.md` begins `Status: locked immutable`. Ids `BL-001...` (one per passing test or gap scenario) - E2 anchors parity scenarios to these ids. Nothing may weaken it afterwards; only a human-approved revision recorded in the status line can change it.
Sections: Method - Pyramid - Passing snapshot (BL ids) - Gap scenarios - Known failing - Reusable fixtures.
