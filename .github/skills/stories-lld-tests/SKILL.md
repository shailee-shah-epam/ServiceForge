---
name: stories-lld-tests
description: E2 Step 3 - feature stories, per-module low-level design, behavioural scenarios, equivalence harness and target test strategy.
---
# Stories, LLD, test design

- `feature-stories.md` - per story: Id, EPIC, tasks covered, modules, the story, ACs, evidence. **Reuse E1 AC ids verbatim**; target-only criteria get `TGT-` prefix. A story whose AC id exists in no E1 document is fabricated: fix it.
- `lld-specs/<module with / replaced by __>.md` - one per routed module that is actually built (Exclude/Defer rows get none): responsibilities, API surface, data ownership, internals, integration; must conform to target-architecture §4; names match the ADR log.
- `behavioral-test-scenarios/<capability>.md` - **one file per capability**, `Given / When / Then`, listing ACs covered. A single combined file breaks coverage checking.
- Two sets, never merged: E1 scenarios test the legacy system (cite as evidence, never restate or overwrite); E2 scenarios test the target. **Parity anchor:** each target scenario names the baseline entry (`BL-0xx`) it matches and the existing probe being ported.
- `target-test-strategy.md` - equivalence harness, reuse assessment, NFR test plan (an NFR with no number: name the test and the measurement that must set the threshold; keep NEEDS-EVIDENCE; do not invent a pass threshold), compliance test plan (every obligation gets a named test and threshold; the §7 isolation designs are tested, not assumed). "A named pattern is not a design" - cite the specific probes.
- **AC coverage self-check:** `python3 tools/check.py coverage`. Non-blocking, but every uncovered id is listed in your summary. Reporting a gap is allowed; summarising it away is not.
Chain to keep intact: legacy file -> feature -> AC -> module -> task -> story -> scenario.
