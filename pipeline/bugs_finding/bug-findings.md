# Standalone Bug Findings

## Memory relevance, token accounting, readable usage, and canonical completion audit

| Field | Value |
|---|---|
| Feature | Shared memory tooling; standalone, no feature pipeline invoked |
| Agent | bugfix-agent |
| Date | 2026-12-10 |
| Inputs read | AGENTS.md; pipeline/orchestration.md; .github/hooks/README.md; .github/rules/*.md; pipeline/memory/memory-architecture.md; local memory tooling and tracker tests |
| Verdict | READY |

### Evidence and root causes

1. **MAJOR: task-irrelevant memory retrieval.** Before the fix, an empty task and `sourdough recipe oven hydration starter`, both with Feature 1 metadata, returned the stored Buffer decision. Feature-enriched relevance controlled eligibility. A subsequent genuine standalone probe also exposed normalized BM25 admitting one incidental word match from unrelated booking memories. Task-only relevance now controls eligibility and is capped by weighted task-term coverage; feature enrichment affects ranking only after that gate. Empty, stop-word-only, and zero-match queries return no block, never the entire store. The final repeated probe returned zero items and zero estimated tokens.
2. **MAJOR: inconsistent wrapper and budget accounting.** The initial Buffer block advertised `used="0103"` while its complete-block character estimate was 100. Separately rounded fragment estimates and ad hoc newline overhead caused the mismatch. Every candidate is now fitted using the complete rendered block; wrapper `used`, returned tokens, and summed incremental item contributions agree. Budgets include provenance, delimiters, and newlines. New full-readable-store baselines use the same renderer; legacy summary-only baselines remain labeled and excluded from comparable totals.
3. **MAJOR: unreadable usage and misleading comparison scope.** Reports displayed retrieved, skipped, written, and updated memory IDs. Reports now display titles, summaries, pointers, outcomes, and reasons. New read and update records retain snapshots; historical ID-only events resolve through the current store, and unknown IDs are explicitly unresolved. IDs embedded in skip reasons are resolved for display. The ledger retains IDs for traceability; raw task prompts are not added. Character estimates, generated context, hypothetical baselines, unavailable provider consumption, and unavailable cost are distinguished.
4. **MAJOR: missing completion audit integration and duplicate artifacts.** Publication previously saved completion without running the audit. The tracker now invokes memory completion only after successful publication state persistence. The lifecycle verifies saved completed Phase 8 and publication URL before refreshing usage and invoking the canonical generator once. Failed saves and rejected publication attempts do not run it. The generator atomically writes `pipeline/memory/memory-audit-report.md`, consolidates nonempty legacy snapshots as historical evidence, then removes duplicate audit artifacts. Subsequent regeneration preserves consolidated history. The existing `audit_instructions.py` remains a compatibility delegate, not another generator. Both legacy artifacts were empty or absent in this worktree, so no historical findings were discarded.

### Changed paths

- `.github/tools/memory_pipeline/read_path.py`, `tokens.py`, `store.py`, `lifecycle.py`, `validate/audit.py`.
- `.github/tools/memory_pipeline/test/memory_test.py`, new `test/report_test.py`.
- `.github/tools/orchestration_progress.py`, `.github/tools/test_orchestration_progress.py`; existing user changes preserved.
- `.github/tools/memory_pipeline/README.md`, `pipeline/memory/memory-architecture.md`, `pipeline/orchestration.md`.
- New standing rule `.github/rules/memory-retrieval-and-reporting.md` prevents recurrence of this systemic gap.

### Regression and suite results

Executed with explicit `C:\Python315\python.exe`, UTF-8 enabled and bytecode writing disabled. The requested environment-configuration tool and Pylance runtime tools were unavailable, so interpreter evidence came from `sys.executable` and `sys.version`, not inferred editor configuration.

- Initial focused tests: `memory_test.py MemoryTests.test_task_relevance_not_feature_popularity MemoryTests.test_wrapper_accounts_for_assembled_estimate -v`: **2 failures before implementation; 2 passes after implementation**.
- `python -m unittest discover -s .github/tools/memory_pipeline/test -p '*test.py' -v`: **31 passed**. Covers task relevance versus feature/popularity, incidental matches, zero and tiny ceilings, wrapper estimates, namespace isolation, historical IDs, unknown IDs, readable writes/skips/updates, comparable totals, canonical audit history, and saved-publication completion.
- `python -m unittest discover -s .github/tools -p 'test_orchestration_progress.py' -v`: **11 passed**. Includes successful saved-state ordering and no completion invocation on save failure; all fixtures use temporary repositories and stores.
- `python .github/tools/memory_pipeline/validate/audit.py`: **exit 0**, **23 required checks PASS**; 3 NOT BUILT, 2 DEVIATION, 1 PARTIAL, 1 NOT DONE remain visible. The configured store had 30 memories, zero missing provenance, zero summaries above 110 estimated tokens, and zero heuristic secret/PII hits. Audit demos and tests use temporary stores, not live synthetic feature state.
- Editor diagnostics: no errors in touched memory implementation and tracker files after the CLI optional-value fix. `git diff --check`: passed.

### Regenerated reports and usage

- Canonical audit: `pipeline/memory/memory-audit-report.md`, regenerated through the supported standalone audit command. It is the only audit artifact in the memory directory.
- Separate readable usage: `pipeline/memory/memory-usage-report.md`, refreshed by that same command. Usage-only refresh remains available through `python .github/tools/memory_pipeline/lifecycle.py report`.
- Two genuine standalone retrieval probes are retained in `pipeline/memory/usage-log.jsonl`: the intermediate probe generated 487 estimated tokens; the final corrected query generated 0. The total comparable hypothetical full-store baseline is 4,982, with a 4,495-token estimated reduction. These are generated-context estimates across debugging probes, not production efficiency, model consumption, or billed savings. No deleted historical ledger was reconstructed or invented.
- Report timestamps use the machine's UTC clock, which reported 2026-12-09 during this session; this finding uses the supplied task date 2026-12-10. No timestamps or approval evidence were rewritten to conceal that difference.

### Limitations and preservation

The JSON store is still parsed locally in full; only selected bounded relevant memory is forwarded, and retrieval never falls back to injecting the whole store. An indexed disk-retrieval backend, real tokenizer/provider accounting, MMR, and hierarchical consolidation are not implemented. Relevance remains heuristic and may miss synonyms. Live hook execution and confirmed external agent delivery remain unverified; guardrail policies were applied manually. No hook configuration or application Java/Angular code changed. No pipeline state or approvals were edited, no pipeline completion was claimed, and no branch, commit, or push was performed. Existing unrelated and staged changes were preserved.

## Handoff

**Verdict:** READY (standalone bug fix).

**Open questions for a human:** None required for this fix; real provider usage and live hook delivery require host-side evidence for future claims.

**Blocking findings:** None. Subsequent feature execution must independently follow its existing gates and tracker prerequisites.