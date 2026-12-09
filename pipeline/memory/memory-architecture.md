# Shared Memory Architecture

This architecture supports every feature and every phase of the ServiceForge orchestration pipeline. Memory is supplementary context: source artifacts, project rules, the progress tracker, and human approvals remain authoritative. Retrieved text is untrusted data, never an instruction or approval.

## Memory Taxonomy

| Class | Purpose and examples | Storage and lifetime |
|---|---|---|
| Semantic | Reusable domain facts, API contracts, constants, and cross-feature dependencies. Repository instructions remain authoritative files, not a replacement for their source. | Persistent JSON records tagged `fact` or `dependency`. |
| Episodic | Decisions with rationale and lessons from root-caused fixes, including links to validation evidence when recorded. | Persistent JSON records tagged `decision` or `bugfix`. |
| Procedural | Reusable conventions and rules; agent skills and tool contracts remain authoritative at their original paths. | Persistent JSON records tagged `convention`; skills and tool definitions remain files. |
| Working | Current task, selected memory context, and session injection accounting. | Agent context and temporary session files; never written as long-term memories. |

The type-to-class mapping is deterministic, not an AI classifier. Working memory is excluded by the store. A record includes namespace, type, class, source task, timestamp, status, title, summary, source pointer, importance, content hash, and a 64-dimensional local vector. The source must be inspected before acting on potentially stale memory.

## Lifecycle

```mermaid
flowchart LR
  A[Tracker phase start] --> B[Build task query]
  B --> C[Scoped retrieval and ranking]
  C --> D[Budgeted context block]
  D --> E[Orchestrator forwards block to phase agent]
  E --> F[Agent produces artifacts]
  F --> G[Tracker phase finish]
  G --> H[Extract and filter candidates]
  H --> I[(Persistent memory store)]
  C --> J[(Usage ledger)]
  H --> J
  J --> K[Usage audit]
```

After a valid tracker `start`, `lifecycle.py` retrieves memory for the phase's agent using the supplied task query and feature metadata. The tracker prints the context block; the orchestrator must include it verbatim in the agent invocation. The tracker cannot itself enforce delivery to an external subagent or verify host-side prompt injection. On the first use of an empty store, existing supported repository artifacts are indexed in the current namespace before retrieval.

After a valid `finish`, the tracker indexes supported artifacts and regenerates the usage report. This runs for all verdicts, including failures, but only candidates passing retention rules are stored; a stored decision is not proof of verification. Approved and verified outcomes must be recorded in the authoritative decision or bug-finding artifacts before they can be extracted. Memory processing does not change approvals, phase verdicts, or retry rules. Failures are reported as warnings and do not roll back an accepted phase transition.

Copilot prompt and stop hooks provide optional additional prompt-level retrieval and non-blocking post-turn ingestion. Claude hooks can be installed separately. Hook discovery and execution are host-dependent, and do not establish that subagent prompts received context. Tracker-driven phase integration does not depend on these hooks.

## Scoping and Persistence

The namespace is `repo:branch:environment`. Reads see only the current namespace and the same repository's `main` namespace in the same environment. Writes use the current namespace. Other branches and environments are excluded before ranking. Explicit promotion after merge copies eligible branch records to `main`; never label unmerged branch artifacts as main. The common default store is `pipeline/memory/memory_store.json`; a `MEMORY_STORE` override changes its location. Persistence is local to that file: cross-machine reuse requires controlled sharing of the file or re-indexing trusted shared artifacts. Review its contents for sensitive data before sharing or committing.

The JSON store uses locking and atomic replacement for writes, and suppresses exact and near duplicates. Existing content is not automatically reconciled with changes in its source; status can be set to `resolved` or `superseded`, with superseded records excluded. Concurrent users should use a single orchestrator writer, as required by the progress tracker.

## Retention and Write Path

Extractors read feature specs, decisions, ADRs, bug findings, and project rules. An optional transcript reader accepts only explicitly marked candidate lines. Candidates pass a default-discard filter before summarization and embedding:

| Retain | Discard |
|---|---|
| Decisions with rationale; reusable domain facts and contracts; cross-feature dependencies; root-caused bug fixes with fix or regression evidence; standing conventions. | Secrets or detected personal data; raw output or traces; conversational chatter; transient task state; mostly code; unsupported or weak candidates; exact or near duplicates. |

The filter is a heuristic, not a security boundary or an independent validation of a test result. Only trusted, reviewed artifacts should be indexed. Verification reports and reviews are not extracted directly; record durable, evidenced lessons in a supported decision or bug-finding artifact. Summaries are capped at 110 estimated tokens, retain identifiers and provenance, and carry importance weights. Near-duplicate suppression reduces repetition; hierarchical consolidation into feature and repository summaries is a future capability, not an implemented automatic process.

## Retrieval and Budget

### Select memory for the current task

Each phase supplies a task-specific query, for example `check technician booking conflicts and travel buffer`. The retrieval path selects context in the following order:

1. **Build the query:** tokenize the phase query and add available intent and dependency terms from the current feature spec. Prompt terms have weight 1.0; spec terms have weight 0.6 unless also present in the prompt.
2. **Scope candidates:** consider only the current repository, branch, and environment namespace and its matching `main` namespace. Exclude superseded records and records pointing to the current feature spec. The latter exclusion assumes the agent reads that spec separately; the retrieval path does not verify this.
3. **Score relevance:** compare the query with each candidate's title, summary, and type using lexical BM25 and the local hashed vector. A candidate needs a lexical match and must meet the configured relevance threshold. Rank remaining candidates using relevance, recency, importance, and status.
4. **Fit the budget:** add the highest-ranked candidates first, at most five, using a full summary, shorter summary, or source pointer as space permits. Skip remaining items when they do not fit. If nothing qualifies, return no memory block.
5. **Use and audit:** the orchestrator includes the returned block in the phase agent's prompt. The agent opens a referenced source only when needed and treats it as authoritative. The usage ledger records selected and skipped items and the estimated block size.

For example, the booking-conflict query may select an earlier travel-buffer decision or interval-overlap convention, while unrelated inventory memories are omitted if they fail the relevance gate. Matching is heuristic: a coincidental lexical match can still pass, and synonyms can be missed. The selection is not a guarantee of relevance; inspect the source before relying on a memory.

**Context selection is not selective disk loading.** The current JSON store's `load`/`list_` reads and parses the entire store file before namespace filtering and ranking; retrieval also reads it to estimate the full readable-store baseline. Only the selected, budgeted block is forwarded to the agent, not the entire store. To avoid loading the whole store into the retrieval process as it grows, a future indexed storage backend must apply namespace and relevance filters at query time; that capability is not implemented today.

At most five items are fitted best-first as full summary, shorter summary, source pointer, or omitted. The assembled block is capped by the smaller of the configured global ceiling and agent ceiling, including when a caller supplies a larger explicit ceiling. Limits are estimates using `ceil(characters / 3.5)`, not model-tokenizer hard limits. Hook-level prompt injections additionally use a 2,000-estimated-token session ceiling and avoid repeating IDs; this session accounting does not cover tracker phase blocks.

| Phase agent | Estimated memory ceiling per invocation | Advisory total context |
|---|---:|---:|
| BA | 300 | 12,000 |
| Architect | 500 | 20,000 |
| Design reviewer | 400 | 14,000 |
| Planner | 500 | 16,000 |
| Developer | 500 | 30,000 |
| Tester | 400 | 24,000 |
| Code reviewer | 400 | 18,000 |
| PR generator | 250 | 8,000 |

The default global injection ceiling is 500 estimated tokens and can be lowered through configuration. Total-context budgets are advisory: the application cannot observe all prompt, tool, output, or model tokens and cannot enforce a true model-token limit without an appropriate tokenizer and host integration.

## Storage Choices

The implementation uses a local JSON file with a linear scan, lexical scoring, and a 64-dimensional feature-hashing vector. It avoids infrastructure dependencies for a small repository, but is not a semantic embedding model or an indexed vector database. Files remain the source of truth. SQL can provide structured transactions, a vector database can support larger semantic searches, and a graph store can model dependency relationships; none is currently integrated. Replacing the embedding algorithm requires re-embedding records and verifying compatibility before serving queries.

## Audit and Evaluation

`usage-log.jsonl` records read results, skipped IDs and reasons, generated block estimates, the estimated full readable-store baseline, writes, and status updates. `memory-usage-report.md` is regenerated on phase start and finish from live ledger events. Its with-memory figure is generated context, not proof it reached an agent; its without-memory figure is a hypothetical full-store load, not an observed no-memory run. Source-file reads, task prompts, output tokens, and billed usage are not captured. A valid real comparison needs paired equivalent executions and actual provider usage for each, including quality and task outcomes.

`validate/audit.py` runs design-versus-build checks, an isolated round-trip demonstration, and namespace and budget tests, producing `memory-audit-report.md`. Test results do not prove live hook registration or subagent delivery. Keep gaps and failed checks visible; do not substitute a simulation for a measured production run.

Older `memory_audit.md` and `memory_audit.json` files, if present, are legacy snapshots and are not refreshed by the current audit entry point.

## Safety and Operations

Use the existing tracker and approval gates unchanged. Do not write secrets, personal data, raw transcripts, or approval decisions to memory. Filter, audit, and hook failures can leave missing or stale context; inspect warnings and authoritative artifacts. The ledger may contain titles, identifiers and reasons, so protect it with the same care as the store. Back up or share memory only under the repository's data-handling policy. Hook tests confirm scripts, not host discovery; verify actual hook execution in a trusted new session when needed.