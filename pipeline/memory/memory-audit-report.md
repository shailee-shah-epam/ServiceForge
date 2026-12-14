# Memory Audit Report

Validation of current code and configured store; this report alone is not evidence that a feature pipeline completed.

| ID | Level | Requirement | Result | Evidence |
|---|---|---|---|---|
| MA-T1 | MUST | Complete memory regression suite passes | **PASS** | OK |
| MA-A1 | MUST | Readable usage, comparable estimates, single canonical audit, and saved-publication completion checks | **PASS** | OK |
| MA-S1 | MUST | Namespace format repo:branch:env | **PASS** | namespace()=serviceforge:feature/SF-2-parts:dev; read_chain=serviceforge:feature/SF-2-parts:dev , serviceforge:main:dev |
| MA-R1 | MUST | Query built from the prompt and active feature spec when available | **PASS** | spec=pipeline/features/feature-1-technician-availability.md; 13 weighted terms; prompt terms weight 1.0, spec terms ≤0.6 |
| MA-W1 | MUST | Write hook is non-blocking (always exit 0, returns fast) | **PASS** | 1 test(s): [MA-W1] hook: post-turn Stop hook is non-blocking (returns in <300ms, exit 0) even with ga |
| MA-W2 | MUST | Retain/Discard filter: discard raw stdout/chatter/secrets/PII, retain only via named rules, with reason codes | **PASS** | 3 test(s): [MA-W2] filter: discards raw stdout, stack traces, chatter, transient state, secrets, PII  / [MA-W2] filter: retains decisions, facts, dependencies, bugfixes and conventions via named / [MA-W2] transcript extraction: only explicitly marked lines become candidates; chatter in  |
| MA-W3 | MUST | Every memory has provenance: source_task, timestamp, type_tag, status (+ namespace, hash) | **PASS** | 1 test(s): [MA-W3] write path: every stored memory carries provenance (source_task, timestamp, type_t |
| MA-W3b | MUST | Configured store meets provenance and summary checks and passes heuristic secret/PII scan | **PASS** | 30 memories; missing provenance: 0; over 110 tokens: 0; secret/PII hits: 0; embedder recorded: hash-ngram-64-v1 |
| MA-W4 | MUST | Write path is idempotent; near-duplicates skipped | **PASS** | 1 test(s): [MA-W4] write path: idempotent -- re-ingesting adds nothing; near-duplicates are skipped ( |
| MA-W5 | MUST | Concurrent writers cannot corrupt or lose data (lock + atomic rename) | **PASS** | 1 test(s): [MA-W5] write path: concurrent writers do not lose updates (lock + atomic rename) |
| MA-W6 | MUST | Summaries ≤ 110 tokens, identifiers preserved | **PASS** | 1 test(s): [MA-W6] write path: summaries are capped at 110 tokens and keep identifiers intact |
| MA-R2 | MUST | Hybrid ranking: relevance-gated; blends relevance + recency + importance; status-weighted; superseded excluded | **PASS** | 3 test(s): [MA-R2,MA-R5] read path: ranking is hybrid -- relevance beats recency/importance, and an i / [MA-R2] read path: recency matters -- with equal relevance the newer memory wins / [MA-R2] read path: superseded memories are never returned; resolved ones rank below active |
| MA-R3 | MUST | Injection never exceeds the token ceiling (500 default; tested down to 40) | **PASS** | 1 test(s): [MA-R3] read path: token ceiling is never exceeded (ceilings 500, 300, 150, 80, 40) |
| MA-R4 | MUST | Progressive disclosure: full -> short -> pointer line -> drop | **PASS** | 1 test(s): [MA-R4] read path: progressive disclosure -- a tight budget degrades items to pointer line |
| MA-R5 | MUST | No relevant memory => inject nothing | **PASS** | 1 test(s): [MA-R2,MA-R5] read path: ranking is hybrid -- relevance beats recency/importance, and an i |
| MA-R6 | MUST | Read hook fails open (never blocks a prompt) | **PASS** | 1 test(s): [MA-R6] hook: JIT hook fails OPEN -- corrupt store, missing store, garbage stdin all exit  |
| MA-R7 | MUST | Session ceiling (2,000) and no re-injection of the same memory | **PASS** | 1 test(s): [MA-R7] hook: JIT hook injects relevant memory to stdout, enforces the session ceiling, ne |
| MA-R8 | MUST | Do not inject content already in working context (active spec) | **PASS** | 1 test(s): [MA-R8] read path: memories derived from the active feature spec are not re-injected (alre |
| MA-S2 | MUST | Reads: own namespace + main only; no leakage across branches/envs | **PASS** | 1 test(s): [MA-S2] namespaces: reads see own branch + main only; other branches and other envs never  |
| MA-S3 | MUST | Writes only to the caller namespace (namespace mandatory) | **PASS** | 1 test(s): [MA-S3] namespaces: writes go only to the caller namespace; store.add refuses a memory wit |
| MA-S4 | MUST | Promotion branch -> main on merge, idempotent | **PASS** | 1 test(s): [MA-S4] promotion on merge: branch memories are copied to main once, with promoted_from |
| MA-H1 | MUST | install_hooks registers Stop + UserPromptSubmit hooks idempotently without removing existing hooks/permissions | **PASS** | ran twice; Stop=2 hooks, UserPromptSubmit=2 hooks |
| MA-E1 | MUST | Isolated round trip: prior decision retrieved for a simulated next feature under budget, with namespace isolation | **PASS** | demo_round_trip.py exit 0; 4 PASS / 0 FAIL checks |
| MA-C1 | SHOULD | Hierarchical consolidation (episode -> feature summary -> repo lesson) when a namespace grows | **NOT BUILT** | summaries and duplicate suppression exist; automatic hierarchical consolidation is not implemented |
| MA-V1 | SHOULD | Real embedding model + vector DB (pgvector) | **DEVIATION** | hash-ngram-64-v1: signed feature hashing of stems + trigrams; lexical BM25 carries most of the relevance signal; synonyms are not matched |
| MA-K1 | SHOULD | Model-accurate token counting | **DEVIATION** | ceil(characters/3.5) of the complete rendered block; approximation, not a model tokenizer or provider usage |
| MA-D1 | SHOULD | Diversity re-ranking (MMR) so near-restatements do not use up the budget | **NOT BUILT** | observed: the 45-minute decision and the TRAVEL_BUFFER_MINUTES fact restate each other and can both be injected |
| MA-G1 | COULD | Graph store for dependency edges | **NOT BUILT** | dependencies use typed records and source pointers; no graph store is integrated |
| MA-O1 | SHOULD | Subagent memory context delivery | **PARTIAL** | tracker start returns bounded context; the orchestrator must forward it to the agent; live host delivery is not verified |
| MA-L1 | SHOULD | Both hooks exercised inside a live Claude Code session | **NOT DONE** | hooks were run with simulated stdin only (no Claude Code CLI in this environment) |
| MA-A2 | MUST | Usage refresh preserves historical ledger bytes and events | **PASS** | 155 ledger events; 9 live reads, including 7 Feature 2 reads; test/demo source flags retained and filtered from usage; ledger bytes unchanged: True |

PASS: 24   NOT BUILT: 3   DEVIATION: 2   PARTIAL: 1   NOT DONE: 1
