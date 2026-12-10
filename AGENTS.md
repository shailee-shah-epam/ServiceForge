# AGENTS.md — ServiceForge

This file is the entry point any coding agent (Claude Code, GitHub Copilot, Codex CLI, or equivalent) should read first when working in this repository. It is intentionally tool-agnostic — every tool-specific file in this repo (`.claude/`, `.github/`) points back to it and to `pipeline/orchestration.md`.

## What this repo is

**ServiceForge** is a Field Service Management platform: work orders, technician scheduling, parts inventory, a customer portal, SLA tracking, mobile dispatch. This boilerplate ships with **Feature 1 — Technician Availability Calendar** already built, as the worked reference for everything built on top of it.

- **Backend:** Java 17, Spring Boot 3, in-memory mock data (no real database — this is a training boilerplate, not a production system).
- **Frontend:** Angular, calling the backend REST API, mock data end to end.

## How to run it

```bash
# Backend (from /backend)
mvn spring-boot:run          # serves http://localhost:8080

# Frontend (from /frontend)
npm install
npm start                    # serves http://localhost:4200
```

## The one rule every agent follows here

**"Develop this feature" is a standing instruction, not a one-off prompt.** Whenever anyone (human or agent) says "develop this feature: <intent>", the work must go through the complete phase sequence and approval gates defined in **[`pipeline/orchestration.md`](pipeline/orchestration.md)**, with the required agents, skills, artifacts, and rules loaded dynamically. Do not skip straight to writing code.

## Where things live

| What | Where |
|---|---|
| The orchestration pipeline (tool-agnostic, read this first) | `pipeline/orchestration.md` |
| Agent role definitions (BA / Developer / Tester) | `.claude/agents/*.md` and `.github/agents/*.agent.md` |
| Skills (reusable how-to knowledge) | `.claude/skills/*/SKILL.md` and `.github/skills/*/SKILL.md` |
| Feature specifications (one file per feature — see the [feature-spec convention](pipeline/features/feature-1-technician-availability.md)) | `pipeline/features/feature-N-<slug>.md` |
| Decisions made while building a feature (what later features must remember) | `pipeline/decisions/feature-N-decisions.md` |
| Project-wide rules | `.github/rules/`; add a rule when a shipped bug reveals a recurring systemic issue |
| Hook behavior and registration | `.github/hooks/README.md` and `pipeline/orchestration.md` |

## Reverse engineering and modernization pipelines
Standing instructions, separate from "develop this feature".
- "reverse engineer this repo" / "run E1" → `pipeline/reverse-engineering-modernization/reverse-engineering-orchestration.md`
- "design the target" / "run E2" / "migrate to Java 21 + React" / "run E3" → `pipeline/reverse-engineering-modernization/modernization-orchestration.md`
- Analyse only `backend/` and `frontend/`. Outputs go to `pipeline/reverse-engineering-modernization/{reverse-engineering,modernization}/`. Scripts are in `…/tools/`; run them from the repo root.
- Role agents: `.github/agents/reverse-engineering-modernization`. Skills: `.github/skills/`.
- Path aliases: `e1/…` = `…/reverse-engineering/…`, `e2/…` = `…/modernization/…`, `e3/…` = `…/modernization/execute/…`.
- Human gates: no agent writes `Status: APPROVED` or runs `gate.py approve`. The person runs it in their own terminal.
- `backend/` and `frontend/` are read-only in E1 and E2. E3 writes only to `target_root`.
- Evidence: cite repo-relative `path:Lstart-Lend` (for example `backend/src/...`). Absent facts say `Not found in source code (searched: …)`.

## Hooks and guardrails

Before acting, every agent must read `.github/hooks/README.md` and the Hook Integration section in `pipeline/orchestration.md`. Follow the documented policies whether or not a hook is active in the current tool. A hook denial is a stop signal: do not retry through another tool, shell, or encoding to bypass it. Treat hook output as enforcement evidence only when the hook is registered and its execution is confirmed; otherwise apply the policy manually and report any unavailable enforcement.Hook decisions are reported with rule IDs (GR-B, GR-R, GR-O, GR-I, GR-S); an ask needs explicit human confirmation and a deny is final.

## Coding conventions

- **Backend (Java/Spring Boot):** package-by-layer (`model`, `data`, `service`, `controller`, `dto`); constructor injection, no field injection; REST endpoints return `ResponseEntity<T>`; validation errors return `400` with an `ApiError` body; not-found returns `404` with an `ApiError` body.
- **Frontend (Angular):** one component per screen area under `src/app/`; HTTP calls isolated in `services/`; no business logic in components — components render and delegate.
- **Both:** no real database, no external services — mock/in-memory data only, seeded at startup. Do not introduce a database dependency without an explicit decision recorded in `pipeline/decisions/`.

## Cross-tool notes

- **Codex / any AGENTS.md-aware CLI agent:** you're already reading the right file. Go to `pipeline/orchestration.md` next.
- **GitHub Copilot:** use this shared guidance, along with the agents in `.github/agents/` and reusable prompt files in `.github/prompts/`.
- **Claude Code:** see `CLAUDE.md` — it imports this file and adds the subagent/skill wiring specific to Claude Code.
