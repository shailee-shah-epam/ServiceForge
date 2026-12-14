---
name: implementation-planning-skill
description: Use to turn an approved spec, requirements, ADR and design review into an implementation plan at pipeline/plans/feature-N-plan.md (Phase 4). Planning only — never code. Primary skill of planner-agent.
---

# Implementation Planning Skill

## Rule of the phase
**Planning only — no code, no edits outside `pipeline/plans/`.** The plan is what the human approves at HG-3 and what developer-agent follows with zero deviation.

## Template
```markdown
# Feature N — Implementation Plan
<header table>

## 1. Component map
| Layer | File (path) | New / Modify | Responsibility | Spec/ADR item |
|---|---|---|---|---|
(backend: model, data, service, controller, dto; frontend: models, services, component; tests)

## 2. Ordered steps
Numbered, each small and independently compilable, in dependency order (model → data → service → controller → dto → frontend). Each step: files touched, the rule/skill that applies, how to know it is done.

## 3. API contract
Endpoint | Method | Request | Success status + body | Error statuses (400/404) + ApiError message

## 4. Data & migration notes
Model changes, seed-data changes, consumers to grep (migration-safety-skill). "None" if none.

## 5. Hooks & guardrails touched
Which guardrail rule IDs (GR-R, GR-O, GR-I, GR-S, GR-B) apply to the files, commands, and tools this feature uses, and what the developer must do to satisfy them (for example: log jobId only, stay within the agent's write scope, expect a confirmation on git push).

## 6. Test plan (tests are written by tester-agent in Phase 6)
Table: Definition-of-Done item / AC → test type (unit service, controller, concurrency, frontend) → key inputs → expected result. Include every edge case from the requirements.

## 7. Verification plan
Build commands (`mvn -q test`, `mvn -q package`, `npm run build`), how to start the app, smoke requests to run.

## 8. Risks & assumptions
Only items that change how the code is written.

## Handoff
**Verdict:** READY | BLOCKED
```

## Quality bar
- Every Definition-of-Done item appears in §6; every file in §1 traces to a spec or ADR item.
- Nothing from the spec's Out of scope appears anywhere.
- Steps are small enough that a failed step is cheap to redo.
- If the ADR and spec disagree, `Verdict: BLOCKED` — do not pick one.
