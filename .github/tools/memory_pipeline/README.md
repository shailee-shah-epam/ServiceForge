# ServiceForge memory pipeline

This local, Python-standard-library pipeline indexes selected project artifacts and retrieves compact, relevant context for Copilot. It is separate from VS Code's built-in agent memory. The original files in `pipeline/` remain authoritative: memories can become stale, are not instructions, and never replace feature approvals or mandatory rules.

## How it works

1. `extract.py` reads supported sections of feature specs, decisions, ADRs, bug findings, and rules. `write_path.py` filters candidates, summarizes retained decisions, facts, dependencies, bug fixes, and conventions, adds provenance and a local hash-based embedding, then stores them in `memory/memory_store.json`. Identical and near-duplicate entries are skipped; writes use a lock and atomic replacement.
2. Namespaces are `repo:branch:environment`. Reads see only the current namespace and the same repository's `main` namespace in the same environment. Branch memory is not automatically promoted after merge.
3. `read_path.py` builds a query from the prompt and, when detected, the active feature spec. It ranks candidates using lexical and embedding relevance, recency, importance, and status; excludes superseded and active-spec entries; and fits up to five results into an estimated 500-token prompt budget, with shorter summaries or source pointers as needed. The hook caps repeated injections at an estimated 2,000 tokens per session. Active-spec entries are excluded on the assumption that the agent has loaded the spec; the hook does not verify that assumption.
4. `.github/hooks/memory.json` uses Copilot's `userPromptTransformed` event to append retrieved context to the model-facing prompt and `agentStop` to start a detached artifact-ingestion worker. The Copilot write hook does not read chat transcripts. Hook failures are non-blocking and empty retrieval leaves the prompt unchanged.

## Setup and use

Use a trusted workspace, select the Copilot session target, and ensure Python 3 is available as `python` on Windows or `python3` on macOS/Linux. Repository hooks must be permitted by VS Code and any organization policy. Start a new Copilot session after changing hooks and check **Chat > Agent Customizations > Hooks** for discovery or warnings. Existing user, plugin, or Claude hooks can also run; check for duplicates.

The first prompt has no indexed context until artifacts have been ingested. From the repository root, initialize the current branch's namespace:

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

The demo reuses `.github/tools/memory_pipeline/memory/memory_store.json` for all features and prints its full path. It preserves existing entries and skips duplicates on subsequent runs. Feature 1 and Feature 2 use the demo namespaces shown in the output; other extracted project artifacts use the current branch namespace. The normal Copilot store at `memory/memory_store.json` is separate and is not modified by the demo unless `MEMORY_STORE` explicitly points to it. The hook's session accounting is kept in the system temporary directory. If no result appears, check the namespace, whether artifacts were ingested, hook warnings, and the source files. A direct script test does not prove that the selected VS Code runtime fired the hooks; verify in a new trusted Copilot session.

## Command reference

Run the following from `.github/tools`. On macOS/Linux, replace `python` with `python3`.

### Demo and validation

```powershell
# Ingest Feature 1 and Feature 2 candidates and run the round-trip checks.
python memory_pipeline/demo_round_trip.py

# Capture the same output in .github/tools/round-trip-log.txt.
python memory_pipeline/demo_round_trip.py > round-trip-log.txt

# Run the requirement-tagged unit tests.
python memory_pipeline/test/memory_test.py -v

# Generate memory/memory-audit-report.md in the repository root and print a results table or JSON.
python memory_pipeline/validate/audit.py
python memory_pipeline/validate/audit.py --json
```

The demo creates or updates its persistent store; it does **not** delete or rebuild it from scratch. To capture a fresh demonstration without deleting an existing store, set `MEMORY_STORE` to a new file path before running it. Each audit run overwrites `memory/memory-audit-report.md` in the repository root with the latest results, even when a required check fails. The audit exits nonzero when a MUST requirement fails; `--json` prints the results as JSON while still generating the Markdown report.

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

### Feature 2 query examples

After running the demo, use its store and Feature 2 namespace to reproduce its planner, developer, and reviewer queries in PowerShell:

```powershell
$previousMemoryStore = $env:MEMORY_STORE
$env:MEMORY_STORE = (Resolve-Path memory_pipeline/memory/memory_store.json).Path
python memory_pipeline/read_path.py --feature 2 --namespace "serviceforge:feature/SF-2-parts:dev" --query "plan how to reserve parts against a job that is already booked and scheduled for a technician"
python memory_pipeline/read_path.py --feature 2 --namespace "serviceforge:feature/SF-2-parts:dev" --query "implement PartReservationService reserveParts with all-or-nothing stock validation under concurrent requests"
python memory_pipeline/read_path.py --feature 2 --namespace "serviceforge:feature/SF-2-parts:dev" --query "a reviewer asks whether part reservations must account for the technician travel buffer between jobs"
$env:MEMORY_STORE = $previousMemoryStore
```

The explicit namespace sees Feature 2 branch memories and the `main` namespace. Active Feature 2 spec entries are excluded from injection, so read the spec separately. The final command restores the previous `MEMORY_STORE` value.
