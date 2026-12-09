# Memory Audit

Generated 2026-12-08 14:07 UTC by `validate/audit_instructions.py` · store `pipeline\memory\memory_store.json` · embedder `hash-ngram-64-v1` (dim None) · 27 memories · task namespace `serviceforge:feature/SF-2-parts:dev` (+ `serviceforge:main:dev`)

## 1. Compliance with the original instructions

| ID | Instruction | Result | Evidence |
|---|---|---|---|
| I0 | Pipeline flow: read memory before each agent, write after, then audit | **PARTIAL** | READ: `read_path.py --agent <name>` works for all 8 pipeline agents. WRITE: `write_path.py --repo [--source-task feature-N]`. AUDIT: this script. The orchestrator is instructed to run the handoff explicitly; the tracker does not automate it, and live subagent injection remains unverified. |
| I1 | Classify memory into semantic, episodic, procedural, working | **FAIL** | 27 stored memories classified {None: 16, 'episodic': 2, 'semantic': 2, 'procedural': 7}; store.add rejects memory_class=working: True; working memory = hook session ledger in OS temp dir (never in store): True. Caveat: class is derived from type_tag ({'fact': 'semantic', 'dependency': 'semantic', 'decision': 'episodic', 'bugfix': 'episodic', 'convention': 'procedural'}), a design choice, not learned. |
| I2 | Retrieve only relevant memory for the current task, not the entire store | **PASS** | read chain for the task = 10 memories / ~834 tokens; each agent got <= 4 items (cap 5), 230-493 tokens, so top-k under a ceiling works. Irrelevant probes with injection: 0/3: A: nothing injected; B: nothing injected; C: nothing injected. The lexical overlap gate reduces hash collisions but can miss relevant synonyms and does not guarantee relevance. |
| I3 | Define a token budget per agent and enforce it automatically | **PARTIAL** | ENFORCED: memory injection per agent (ba=290/300, architect=481/500, design-reviewer=393/400, planner=493/500, developer=486/500, tester=390/400, review=390/400, pr-generator=230/250); unknown agent rejected: True; memory <= 5% of total_context for all agents: True; progressive disclosure + ceiling unit tests MA-R3/MA-R4. NOT ENFORCED: total_context per agent (prompt+artifacts+output) is an uncalibrated proposal; the pipeline cannot see model usage. |
| I4 | After execution store useful decisions, lessons learned, validated solutions | **PARTIAL** | WORKS: filter keeps only decisions-with-reason, root-caused bugfixes, conventions, facts, dependencies (store: {'decision': 6, 'fact': 4, 'bugfix': 1, 'convention': 14, 'dependency': 2}); synthetic end-turn transcript -> 2 added (decision, bugfix), chatter ignored, re-ingest of repo artifacts adds 0 (idempotent: True); a bugfix needs root cause + fix/regression test (R4). GAPS: the documented orchestration handoff is manual rather than automated by the tracker; 'lesson learned' is only the bugfix type; no human/validator sign-off flag on a memory. |
| I5 | Memory persists and is reused across different feature executions | **PASS** | fresh process, namespace serviceforge:feature/SF-2-parts:dev: Feature-1 memory from main retrieved at rank #1 for a Feature-2 reviewer prompt; store file reloads with 27 memories; namespace isolation (own branch + main only) and idempotent promotion covered by tests MA-S2/MA-S4. |
| I6 | Audit report shows memory retrieved, skipped, updated, actual token consumption | **PARTIAL** | this report; ledger `pipeline\memory\usage-log.jsonl` has {'read': 24, 'write': 2, 'update': 0}. Retrieved/skipped (with reason)/tokens are recorded per read; writes record added/skipped/discarded. LIMITS: 'updated' = status transitions only (demonstrated on scratch copy: 1 logged) -- there is no in-place content update, near-duplicates are skipped; 'actual tokens' = estimated tokens of injected memory (chars/3.5), not model-billed tokens. |
| I7 | Compare token consumption with vs without memory | **PARTIAL** | context-loading proxy over 8 agents: with memory 3153 tokens; without = load the whole read-chain store 6672 or load all 9 memory-source files present 36856 (naive full-load baseline). LIMIT: no end-to-end run with/without memory exists, so model-billed savings and answer quality are unmeasured. |

PASS: 2   PARTIAL: 5   GAP: 0   FAIL: 1

## 2. Per-agent run audit: memory retrieved, skipped, tokens

Prompts are illustrative (one per pipeline agent, Feature-2 scenario), not captured from live agent runs. Tokens are estimates. Ledger run id `20261208T140708Z`.

| Phase | Agent | Ceiling | Injected | % of ceiling | % of total_context | Retrieved | Skipped |
|---|---|---|---|---|---|---|---|
| 1 | ba-agent | 300 | 290 | 97% | 2.4% | 3 | 7 |
| 2 | architect-agent | 500 | 481 | 96% | 2.4% | 4 | 6 |
| 3 | design-reviewer-agent | 400 | 393 | 98% | 2.8% | 3 | 7 |
| 4 | planner-agent | 500 | 493 | 99% | 3.1% | 4 | 6 |
| 5 | developer-agent | 500 | 486 | 97% | 1.6% | 4 | 6 |
| 6 | tester-agent | 400 | 390 | 98% | 1.6% | 3 | 7 |
| 7 | review-agent | 400 | 390 | 98% | 2.2% | 3 | 7 |
| 8 | pr-generator-agent | 250 | 230 | 92% | 2.9% | 2 | 8 |

**ba-agent** — "draft requirements for reserving parts against a booked job for a technician"
- Retrieved: `mem_cc9c4940ad` episodic/decision L2 130t s=0.81; `mem_51e80327d7` semantic/fact L1 72t s=0.771; `mem_eb2e3366cd` semantic/dependency L0 38t s=0.765
- Skipped: 3× insufficient lexical overlap; 4× token budget

**architect-agent** — "design the part reservation service so concurrent requests cannot oversell stock"
- Retrieved: `mem_149eef2887` episodic/decision L2 101t s=0.789; `mem_98c7af7c59` episodic/decision L2 133t s=0.662; `mem_eb2e3366cd` semantic/dependency L2 119t s=0.602; `mem_af3e2c9c7e` semantic/dependency L1 78t s=0.595
- Skipped: 6× insufficient lexical overlap

**design-reviewer-agent** — "review the part reservation design against the technician travel buffer and interval overlap rule"
- Retrieved: `mem_cec5460697` procedural/convention L2 121t s=0.851; `mem_51e80327d7` semantic/fact L2 129t s=0.781; `mem_cc9c4940ad` episodic/decision L1 92t s=0.762
- Skipped: 1× insufficient lexical overlap; 6× token budget

**planner-agent** — "plan how to reserve parts against a job that is already booked and scheduled for a technician"
- Retrieved: `mem_eb2e3366cd` semantic/dependency L2 119t s=0.789; `mem_149eef2887` episodic/decision L2 101t s=0.668; `mem_6d36f124f3` semantic/fact L2 93t s=0.649; `mem_cc9c4940ad` episodic/decision L2 130t s=0.581
- Skipped: 2× insufficient lexical overlap; 4× token budget

**developer-agent** — "implement PartReservationService reserveParts with all-or-nothing stock validation under concurrent requests"
- Retrieved: `mem_149eef2887` episodic/decision L2 101t s=0.783; `mem_eb2e3366cd` semantic/dependency L2 119t s=0.654; `mem_af3e2c9c7e` semantic/dependency L2 138t s=0.646; `mem_98c7af7c59` episodic/decision L1 77t s=0.632
- Skipped: 6× insufficient lexical overlap

**tester-agent** — "write regression tests for overlapping technician bookings including the 45 minute travel buffer"
- Retrieved: `mem_51e80327d7` semantic/fact L2 129t s=0.844; `mem_cc9c4940ad` episodic/decision L2 130t s=0.84; `mem_cec5460697` procedural/convention L1 81t s=0.629
- Skipped: 5× insufficient lexical overlap; 2× token budget

**review-agent** — "a reviewer asks whether part reservations must account for the technician travel buffer between jobs"
- Retrieved: `mem_51e80327d7` semantic/fact L2 129t s=0.816; `mem_cc9c4940ad` episodic/decision L2 130t s=0.81; `mem_cec5460697` procedural/convention L1 81t s=0.606
- Skipped: 7× token budget

**pr-generator-agent** — "prepare the pull request description for the part reservation feature with test evidence and decisions"
- Retrieved: `mem_149eef2887` episodic/decision L2 101t s=0.764; `mem_98c7af7c59` episodic/decision L1 77t s=0.68
- Skipped: 5× insufficient lexical overlap; 3× token budget

Irrelevant-prompt probes (planner-agent ceiling): A: nothing injected; B: nothing injected; C: nothing injected.

## 3. Updated / written

- Re-ingest of the feature-pipeline artifacts into a scratch copy of the store (27 memories): added 6, skipped 5 as duplicates, discarded 1 by the filter. A second ingest added no records: True. The real store was not modified by this audit.
- Synthetic end-of-turn transcript (scratch copy): added decision `mem_09e715a748` (R1); added bugfix `mem_bcba902859` (R4).
- Status updates (scratch copy): `mem_cc9c4940ad` active→resolved.

## 4. With vs without memory (context-loading proxy)

| Baseline | Tokens per agent | Tokens across 8 agents | Memory saves |
|---|---|---|---|
| With memory (retrieved, per-agent ceiling) | 394 avg | 3153 | — |
| Without: load whole read-chain store | 834 | 6672 | 53% |
| Without: load all 9 source artifacts present | 4607 | 36856 | 91% |

Reading this honestly: the corpus is tiny (a few hundred tokens of memories), so absolute savings are small and grow with corpus size. Baselines are upper bounds (a real agent would not always load everything), and progressive-disclosure lines point agents to source files they may still open. No agent was executed with and without memory.

## 5. Existing design-vs-build checks

- Unit tests: 22/22 pass; failing: none.
- `validate/audit.py`: {'PASS': 19, 'BLOCKED': 1, 'DEVIATION': 5, 'NOT BUILT': 3, 'NOT DONE': 2}
- Consult the generated design audit for individual blocked checks and deviations; the round-trip scenario is simulated, not evidence of a live Feature 2 run.

## 6. Findings

1. **Missing inputs:** 3 source file(s) referenced by stored memories are absent from this checkout: `pipeline/adr/feature-2-adr.md`, `pipeline/bugs_finding/bug-findings.md`, `pipeline/features/feature-2-parts-stock-reservation.md`. Those memories were preserved and cannot be re-derived or fact-checked here.
2. **Hook targets:** both scripts exist under `.github/tools/memory_pipeline/hooks/`: True. This does not verify host discovery or live execution.
3. **Embedder is a stand-in:** `hash-ngram-64-v1` (64-d signed feature hashing); no synonym matching. Swap for a real embedding model / pgvector. `meta.embedder` is recorded and checked only by `audit.py`; read/write never verify it, so a swapped model would silently mix vector spaces unless every record is re-embedded.
4. **Relevance tradeoff:** 0 of 3 unrelated probes injected a memory. The lexical overlap gate limits single-word and hash-collision matches but can miss synonyms; test again with real feature inputs.
5. **Budgets are binding:** 6 of 8 agents dropped candidates for 'token budget' and agents used 92–99% of their ceiling. Either the ceilings are tight for this corpus or ranking fills to the limit; calibrate from the usage ledger before trusting the proposed numbers.
6. **Subagents:** orchestrator must call `read_path.py --agent <name>` and prepend the output; the hook does not see subagent prompts (unverified in a live session, MA-L1).
7. **Not built:** hierarchical consolidation (MA-C1), diversity re-ranking so near-restatements do not both use budget (MA-D1), class-aware quotas per agent, automatic supersession (status changes are manual via `set_status`).
