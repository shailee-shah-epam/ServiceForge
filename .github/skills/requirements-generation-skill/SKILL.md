---
name: requirements-generation-skill
description: Use after the feature spec exists to expand it into user stories, acceptance criteria, edge cases, dependencies, and metrics at pipeline/requirements/feature-N-requirements.md. Primary skill of the ba-agent for Phase 1 (Requirements) alongside spec-generation-skill.
---

# Requirements Generation Skill

## When to use
Phase 1, immediately after `spec-generation-skill` produced `pipeline/features/feature-N-<slug>.md`. The spec defines scope; this file expands it. If the two conflict, **the spec wins**.

## Template (follow exactly; reference example: `pipeline/requirements/feature-2-requirements.md`)
```markdown
# Requirements — Feature N: <Name>
<header table + one line: "Derived from <spec path>. If anything here conflicts with the spec, the spec wins.">

## User stories
1. **As a <role>**, I want <capability>, so <outcome>.

## Acceptance criteria
| # | Given | When | Then |
|---|---|---|---|
| AC1 | ... | ... | ... |

## Edge cases
- **<name>** — <what must happen, and the status code/error shape>

## Dependencies
- **<Feature/decision/convention>** — <exactly what is reused and why>
- **Not a dependency**: <what looks related but is not, with reason>

## Metrics
- **<signal>** — <how a tester can observe it>

## Handoff
(per .github/rules/phase-handoff-contract.md)
```

## How to do it well
- One acceptance criterion per Definition-of-Done item **at minimum**, each phrased so a tester can write one pass/fail test (name the HTTP status and `ApiError` shape where relevant).
- Edge-case checklist to walk every time: zero/negative values, unknown ids, empty collections, duplicates within one request, boundary values (exactly-at-limit), repeated/retried calls (idempotency), concurrent access to the in-memory store, interaction with `.github/rules/*.md`.
- Stories name a role from the product (dispatcher, technician, customer). No invented roles.
- Use synthetic data only (`.github/rules/no-pii-in-logs-or-prompts.md`).
- Anything you cannot decide from the spec → "Open questions for a human" in the Handoff, with your stated assumption.
