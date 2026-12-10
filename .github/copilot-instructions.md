# Copilot instructions — ServiceForge

Read `AGENTS.md` at the repo root first — it is the tool-agnostic entry point every tool in this repo shares. This file only adds Copilot-specific pointers.

## The pipeline

Any "develop this feature: `<intent>`" request must go through the three-step pipeline in `pipeline/orchestration.md` 

## Reverse engineering and modernization pipelines (Java 17 + Angular → Java 21 + React)

Two **standing instructions**, separate from "develop this feature". They have their own playbooks and gates, and they never route through `pipeline/orchestration.md`.

| When someone says | Follow |
|---|---|
| "reverse engineer this repo", "run E1", "document the as-is system" | `reverse-engineering-modernization/reverse-engineering-orchestration.md` |
| "modernize / design the target", "run E2" (mode **design**) | `reverse-engineering-modernization/modernization-orchestration.md` |
| "migrate to Java 21 + React", "run E3" (mode **execute**) | `reverse-engineering-modernization/modernization-orchestration.md` |

Pipeline 2 refuses to start until Pipeline 1 passes `python3 tools/check.py prereq`. "Develop this feature" requests are unaffected.

### Where things live
| What | Where |
|---|---|
| Playbooks (read first) | `reverse-engineering-modernization/reverse-engineering-orchestration.md`, `reverse-engineering-modernization/modernization-orchestration.md` |
| Role agents for these pipelines | `,github/agents/reverse-engineering-modernization/<name>.agent.md` |
| Skills the role agents load | `.github/skills/<name>/SKILL.md` |
| Deterministic scripts | `reverse-engineering-modernization/tools/*.py` |
| Generated documents, gates, status, config | `reverse-engineering-modernization/` (`reverse-engineering/`, `modernization/`, `guardrails/`, `status.md`, `config.json`, `pipeline.json`) |
| Migrated code (execute mode only) | `target_root`, a separate git worktree outside this repo |
