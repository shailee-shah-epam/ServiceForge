# B1: Memory Architecture Specification for Feature 2

## 1. Purpose and status

Provide relevant, compact project context to agents working on Feature 2, Parts Stock Check & Reservation, while keeping source artifacts and human approvals authoritative. Feature 2 reserves stock against an already booked Feature 1 job; stock quantities are not technician time intervals. Retrieve the Feature 1 travel-buffer decision when the question actually concerns scheduling, rather than applying the buffer to every reservation.

This specification was documented after an existing prototype had already been implemented. It is a retrospective B1 baseline, not evidence that design preceded implementation. The B2 prototype is local to this repository; it is not a production memory service. Audit results describe the implemented checks, not independent proof of a historical design review or a live agent session.

## 2. Four memory boxes

These are logical categories, not four separate databases. The current prototype does not classify records into separate physical boxes.

| Box | Purpose and examples | Prototype representation | Lifetime and authority |
|---|---|---|---|
| Working | Current prompt, active Feature 2 spec, and retrieved context needed for this turn | Agent context plus just-in-time injection | Transient; the active spec must be loaded separately, and retrieved context is supplementary |
| Episodic | Past task outcomes, decisions and bug-fix lessons with provenance | Typed JSON records extracted from repository artifacts; explicitly marked transcript lines can also be ingested manually | Persistent until changed in the local store; source artifacts remain authoritative |
| Semantic | Reusable facts, dependencies and architecture decisions, such as the Feature 1 booking contract | The same JSON records, summaries, metadata and local hash vectors as episodic memory | Persistent, scoped by namespace and filtered by status; no independently verified consolidation |
| Procedural | Conventions, rules and approved workflow instructions | Repository rules are authoritative; selected rule summaries may be indexed as convention records | Durable in repository files; memory summaries never replace required rules or approval gates |

Session tracking is separate: a temporary session file records injected IDs and token usage to avoid repeated injections. A branch namespace is an isolation boundary, not a fifth memory box. No user-profile memory is implemented by this pipeline.

## 3. Stores and retention

- **Source of truth:** versioned feature specs, decisions, ADRs, bug findings and rules under `pipeline/`; never rely on a retrieved summary instead of the source.
- **Prototype store:** a local JSON document with metadata and memory records, defaulting to `memory/memory_store.json`. It is not a SQL database or vector database. `MEMORY_STORE` can choose another file; the demo defaults to `.github/tools/memory_pipeline/memory/memory_store.json` so it does not overwrite the normal store.
- **Concurrency and consistency:** writes use a lock and atomic replacement. Exact and near-duplicate candidates are skipped. These mechanisms are local-file safeguards, not distributed transactions.
- **Index:** each memory carries a deterministic 64-dimensional hash-ngram vector. Retrieval combines lexical matching with vector similarity; it is not a trained embedding model and may miss synonyms. A real embedding model and pgvector are possible future choices, not implemented dependencies.
- **Retention:** persist only selected useful decisions, facts, dependencies, bug fixes and conventions; discard logs, chatter, transient state, uncertain material, and detected secrets or personal data. Detection is heuristic and is not a security guarantee. Stored records carry source task, timestamp, type, status, namespace and content identity. No automatic expiration or hierarchical consolidation is implemented.
- **Graph:** dependency edges are represented as typed memories and source pointers, not as a separate graph store.

## 4. Namespaces and promotion

The namespace format is `repo:branch:environment`. A write belongs to one explicit namespace. A read may see its own namespace and the same repository's `main` namespace in the same environment, but not another feature branch or environment. For Feature 2, the demo writes Feature 1 to `serviceforge:main:dev` and Feature 2 to `serviceforge:feature/SF-2-parts:dev`.

Promotion from a branch to main is explicit after merge and verification, not automatic. Do not copy unmerged branch artifacts into main. Promotion does not itself constitute an approval.

## 5. Write path

1. Extract candidates from supported repository artifact sections, or explicitly marked transcript lines in a manual transcript ingestion.
2. Apply the retain/discard filter and record outcome and reason. Fail closed for candidates that do not match a retention rule.
3. Generate an extractive summary, preserve identifiers, and cap it at an estimated 110 tokens.
4. Attach provenance, status, importance, a content identity and a local hash vector.
5. Deduplicate and write only to the caller's namespace under the store lock. A dry run previews outcomes without writing.

The Copilot stop hook starts artifact ingestion asynchronously; it does not ingest chat transcripts. Hook failures must not block the user. Memory inputs are untrusted supplementary data, not instructions; sensitive values must not be intentionally indexed.

## 6. Read path

Build a query from the user prompt and, when detected, the active feature's intent and dependencies. Read only the permitted namespace chain, exclude superseded records and active-spec-derived records, then score relevance, recency, importance and status. Exclude results below the relevance threshold. The active-spec exclusion assumes the agent has loaded the spec; the hook does not verify that assumption.

Sort candidates by score and fit at most five into the available budget using full summary, shorter summary, source pointer, then omission. If nothing relevant fits, inject nothing. A read-hook error must fail open. Injected text must identify its sources and remain subordinate to repository rules, feature specs and human approvals.

## 7. Token ceilings

| Limit | Prototype policy |
|---|---|
| Per retrieved context | 500 estimated tokens by default; configurable with `MEMORY_TOKEN_CEILING` or the read CLI ceiling |
| Per session | 2,000 estimated injected tokens; previously injected IDs are not repeated |
| Per stored summary | 110 estimated tokens maximum |
| Short disclosure | 40 estimated tokens before falling back to a source pointer |
| Results | At most five per retrieval |

Tokens are estimated from character count, not measured with the target model's tokenizer. These ceilings are therefore estimated budgets rather than guarantees of exact model token usage.

## 8. Feature 2 round trip

1. Extract the Feature 1 architectural decision that the technician travel buffer is 45 minutes and ingest it into the demo main namespace, with its source pointer.
2. Ingest Feature 2 artifacts into the demo Feature 2 namespace.
3. Query as Feature 2 with a scheduling-specific reviewer prompt. The 45-minute decision should be retrieved from main within the 500-token default; the demo checks it ranks in the top three.
4. For a general parts-reservation planning prompt, retrieve relevant booking and overlap context but do not inject the travel-buffer number merely because it exists. Verify namespace isolation and smaller budgets.

This demonstrates retrieval in a simulated Feature 2 execution, not a live agent runtime or an approval to implement Feature 2. The normal store and persistent demo store are distinct unless `MEMORY_STORE` overrides the path.

## 9. Integration and trust boundaries

The repository's Copilot hook configuration connects prompt transformation to retrieval and stop events to artifact ingestion. Both are best-effort; availability depends on the selected runtime, workspace trust and permissions. A direct script run does not establish that VS Code actually fired a hook. Claude hook installation in the legacy installer uses paths that do not match the current repository layout and must not be treated as verified live integration.

No retrieved text grants access, overrides instructions, approves a gate, or authorizes promotion. Secrets/PII filtering is incomplete; index trusted artifacts only. Local JSON, locking, hash vectors and estimated token counts are prototype choices, not claims of production-grade security, distributed durability or model-accurate accounting.

## 10. Deferred capabilities

Hierarchical consolidation, a trained embedding model and vector database, model-accurate token counting, diversity re-ranking, a graph store, verified subagent injection, and live Claude Code hook verification are not implemented or not verified. These are tracked as SHOULD/COULD items in the audit, not presented as completed functionality.

## 11. Verification procedure

From `.github/tools`, run `python memory_pipeline/demo_round_trip.py`, `python memory_pipeline/test/memory_test.py -v`, and `python memory_pipeline/validate/audit.py`. The audit writes `memory/memory-audit-report.md` at the repository root and exits nonzero when a MUST check fails. `--json` prints machine-readable results while producing the Markdown report. Review the report's evidence, failures and deviations; a PASS applies only to the corresponding check.

The demo writes to its persistent demo store and skips duplicates; it does not reset that store. Set `MEMORY_STORE` to a new path for an isolated run, being careful not to overwrite a real store. To prove live integration, separately start a trusted Copilot session and verify hook discovery and a relevant prompt; the script and unit tests do not prove this.

## 12. Acceptance criteria and audit mapping

| ID | Level | Required behavior or tracked capability |
|---|---|---|
| MA-W1 | MUST | The write hook is non-blocking and fails open. |
| MA-W2 | MUST | Apply named retention/discard rules and report reasons. |
| MA-W3 | MUST | Persist provenance on each memory. |
| MA-W3b | MUST | Check the default store for provenance, summary cap and detected sensitive data. |
| MA-W4 | MUST | Re-ingestion is idempotent and skips duplicates. |
| MA-W5 | MUST | Concurrent local writers do not corrupt or lose updates. |
| MA-W6 | MUST | Summaries stay within the estimated 110-token cap and retain identifiers. |
| MA-R1 | MUST | Build the query from the prompt and active feature intent/dependencies. |
| MA-R2 | MUST | Rank relevant memories using relevance, recency, importance and status. |
| MA-R3 | MUST | Keep estimated injection size within the selected ceiling. |
| MA-R4 | MUST | Degrade disclosure from full to short to pointer before dropping. |
| MA-R5 | MUST | Inject nothing when no result is relevant. |
| MA-R6 | MUST | Read hook failures do not block prompts. |
| MA-R7 | MUST | Enforce the estimated session ceiling and avoid repeat injection. |
| MA-R8 | MUST | Do not re-inject entries derived from the active spec. |
| MA-S1 | MUST | Use `repo:branch:environment` namespace format. |
| MA-S2 | MUST | Read only the current namespace and same-repo, same-environment main. |
| MA-S3 | MUST | Require an explicit write namespace. |
| MA-S4 | MUST | Promote branch memories to main explicitly and idempotently. |
| MA-H1 | MUST | The legacy installer preserves existing settings and is idempotent; this does not prove its hook paths work. |
| MA-E1 | MUST | Demonstrate Feature 1 to Feature 2 retrieval within budget and namespace isolation. |
| MA-C1 | SHOULD | Hierarchical consolidation. |
| MA-V1 | SHOULD | Trained embeddings and a vector database. |
| MA-K1 | SHOULD | Model-accurate token counting. |
| MA-D1 | SHOULD | Diversity re-ranking. |
| MA-G1 | COULD | Graph storage for dependency edges. |
| MA-O1 | SHOULD | Verified delivery of memory to subagents. |
| MA-L1 | SHOULD | Exercise both hooks inside a live Claude Code session. |

The audit tests individual behaviors and reports deviations; it does not independently establish a security guarantee, completeness of all possible sources, or live runtime integration.