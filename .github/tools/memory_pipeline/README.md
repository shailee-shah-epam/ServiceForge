# ServiceForge memory pipeline

This local, Python-standard-library pipeline indexes selected project artifacts and retrieves compact, relevant context for Copilot. It is separate from VS Code's built-in agent memory. The original files in `pipeline/` remain authoritative: memories can become stale, are not instructions, and never replace feature approvals or mandatory rules.

## How it works

1. `extract.py` reads supported sections of feature specs, decisions, ADRs, bug findings, and rules. `write_path.py` filters candidates, summarizes retained decisions, facts, dependencies, bug fixes, and conventions, adds provenance and a local hash-based embedding, then stores them in `pipeline/memory/memory_store.json`. Identical and near-duplicate entries are skipped; writes use a lock and atomic replacement.
2. Namespaces are `repo:branch:environment`. Reads see only the current namespace and the same repository's `main` namespace in the same environment. Branch memory is not automatically promoted after merge.
3. `read_path.py` builds a query from the prompt and, when detected, the active feature spec. It ranks candidates using lexical and embedding relevance, recency, importance, and status; excludes superseded and active-spec entries; and fits up to five results into an estimated 500-token prompt budget, with shorter summaries or source pointers as needed. The hook caps repeated injections at an estimated 2,000 tokens per session. Active-spec entries are excluded on the assumption that the agent has loaded the spec; the hook does not verify that assumption.
4. The orchestration tracker invokes `lifecycle.py` on accepted phase start and finish. Start returns a context block that the orchestrator must include in the phase agent prompt; finish ingests eligible artifacts. Both regenerate `memory-usage-report.md`. Failures are warnings and do not alter phase or gate state.
5. `.github/hooks/memory.json` optionally uses Copilot's `userPromptTransformed` event to append retrieved context to the model-facing prompt and `agentStop` to start a detached artifact-ingestion worker. Hook availability is host-dependent; the Copilot write hook does not read chat transcripts. Hook failures are non-blocking and empty retrieval leaves the prompt unchanged.

## Setup and use

Use a trusted workspace, select the Copilot session target, and ensure Python 3 is available as `python` on Windows or `python3` on macOS/Linux. Repository hooks must be permitted by VS Code and any organization policy. Start a new Copilot session after changing hooks and check **Chat > Agent Customizations > Hooks** for discovery or warnings. Existing user, plugin, or Claude hooks can also run; check for duplicates.

The tracker automatically indexes eligible repository artifacts on its first start when the store is empty. Optional manual initialization of the current branch's namespace is also available:

```sh
python .github/tools/memory_pipeline/write_path.py --repo
```

Use `python3` on macOS/Linux. The stop hook refreshes the current branch asynchronously after subsequent turns. Only index trusted artifacts: the filter rejects some sensitive content, but is not a security guarantee. The store is local and Git-ignored; do not treat it as a shared source of truth.

For a branch to inherit `main` memories, seed `main` while on `main`, or explicitly index the appropriate main-branch artifacts into `serviceforge:main:dev`. Do not label unmerged branch artifacts as main. After merging and verifying branch artifacts, promotion is explicit:

```sh
python .github/tools/memory_pipeline/promote.py "serviceforge:feature/SF-2-parts:dev" "serviceforge:main:dev"
```

The default namespace uses the repository folder name in lowercase, the Git branch (falling back to `main`), and `dev`. `MEMORY_REPO`, `MEMORY_BRANCH`, `SF_ENV`, `MEMORY_FEATURE`, `MEMORY_STORE`, and `MEMORY_TOKEN_CEILING` override the corresponding defaults. Set `MEMORY_FEATURE` when feature detection from the progress file or branch name does not match the work. An explicitly supplied namespace must use the same repository and environment as the intended readers.

Inspect retrieval without invoking a hook, or run the demo and tests:

```sh
python .github/tools/memory_pipeline/read_path.py --query "technician booking travel buffer" --feature 2
python .github/tools/memory_pipeline/demo_round_trip.py
python .github/tools/memory_pipeline/test/memory_test.py
```

The demo reuses `.github/tools/memory_pipeline/memory/memory_store.json` and prints its full path. It preserves existing entries and labels the next-feature example as synthetic. `MEMORY_STORE` overrides the demo location as well as the normal store; use a scratch path to avoid mixing synthetic data into live memory. Hook session accounting is kept in the system temporary directory. A direct script test does not prove that the selected VS Code runtime fired hooks or that a subagent received tracker output.

## Command reference

Run the following from `.github/tools`. On macOS/Linux, replace `python` with `python3`.

### Demo and validation

```powershell
# Ingest Feature 1 and a synthetic next-feature candidate and run the round-trip checks.
python memory_pipeline/demo_round_trip.py

# Capture the same output in .github/tools/round-trip-log.txt.
python memory_pipeline/demo_round_trip.py > round-trip-log.txt

# Run the requirement-tagged unit tests.
python memory_pipeline/test/memory_test.py -v

# Generate memory-audit-report.md next to the configured store and print a results table or JSON.
python memory_pipeline/validate/audit.py
python memory_pipeline/validate/audit.py --json
```

The demo creates or updates its persistent store; it does **not** delete or rebuild it from scratch. Set `MEMORY_STORE` to a new scratch path for a fresh demo. Each design audit runs its demo against a temporary store, and overwrites `memory-audit-report.md` next to the configured live store even when a required check fails. The audit exits nonzero when a MUST requirement fails. The automatically generated `memory-usage-report.md` contains live ledger events and estimated, not billed, token comparisons.

### Ingest and retrieve

```powershell
# Ingest repository artifacts, preview changes, or print a JSON report.
python memory_pipeline/write_path.py --repo
python memory_pipeline/write_path.py --repo --dry-run
python memory_pipeline/write_path.py --repo --json

# Ingest a transcript; replace the example path with an existing JSONL file.
python memory_pipeline/write_path.py --transcript "path/to/transcript.jsonl" --source-task feature-1

# Query the current namespace, optionally specifying a feature and token ceiling.
python memory_pipeline/read_path.py --query "your prompt here"
python memory_pipeline/read_path.py --feature 2 --query "your prompt here" --ceiling 500
python memory_pipeline/read_path.py --query "your prompt here" --json

# Promote branch memories to main after merging and verifying the artifacts.
python memory_pipeline/promote.py "serviceforge:feature/SF-2-parts:dev" "serviceforge:main:dev"
```

Phase start and finish invoke the memory lifecycle automatically through the orchestration tracker.

Retrieval requires relevance to the supplied task before feature enrichment can influence ranking. Empty or unrelated tasks inject nothing, never the entire store. Budgets measure the full rendered block with `ceil(characters / 3.5)`, including its wrapper, not actual provider tokens. The JSON store is still parsed locally in full; only selected bounded context is sent to the agent.

After successful `publish` state persistence, completion refreshes usage and runs `validate/audit.py` once. Phase finishes and READY drafts do not generate a completion audit. `memory-audit-report.md` is the only audit artifact; nonempty legacy snapshots are consolidated as historical evidence before duplicate files are removed. `validate/audit_instructions.py` delegates to the same generator.

`memory-usage-report.md` remains a separate usage report with memory IDs, skip reasons, outcomes, and updates. IDs are displayed directly from ledger entries, without resolving them to titles, summaries, or source pointers. Comparable totals exclude older summary-only baselines, and actual provider consumption and cost remain unavailable. Regenerate usage without claiming pipeline completion:

```sh
python .github/tools/memory_pipeline/lifecycle.py report
```
