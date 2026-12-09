---
name: adr-generation-skill
description: Use whenever recording an Architecture Decision Record (ADR) for a feature under pipeline/adr/. This is the feature-planner agent's primary skill — load it before writing any ADR.
---

# ADR Generation Skill

## When to use this

After a feature spec exists under `pipeline/features/feature-N-<slug>.md`, and its design involves a technical decision worth recording — e.g. shared mutable state, concurrency, a new external dependency, or a notable Angular/Spring Boot/data-model tradeoff. Not every feature needs one; routine CRUD specs with no real alternative to weigh don't.

## The template (must be followed exactly)

```markdown
# Feature N — Architecture Decision Record

| Field | Value |
|---|---|
| **Feature spec** | pipeline/features/feature-N-<slug>.md |

## 1. Context
<What problem are you solving? One or two paragraphs, naming the specific risk (race condition, duplicate request, data-model shape change, etc.) — not a restatement of the feature's one-line intent.>

## 2. Decision
### Angular UI
<What changes, concretely. If nothing changes here, say so explicitly rather than omitting the section.>

### Spring Boot backend
<What changes, concretely — package/class level, not just "add validation".>

### MockDataStore
<What changes to the in-memory model/collections, concretely. If nothing changes here, say so explicitly.>

## 3. Reason
<Why this approach was chosen over at least one named, concrete alternative that was rejected — not a justification of the chosen approach in isolation.>

## 4. Impact
<Exactly one risk, stated specifically enough that someone could verify later whether it happened, and how it will be handled — a mitigation, or an explicit trigger for revisiting the decision.>
```

## Naming and location

- File path: `pipeline/adr/feature-N-adr.md`.
- `N` is the feature number of the spec this ADR is for — the same `N` as that feature's `pipeline/features/feature-N-<slug>.md` — not an independent counter. If an ADR already exists at that path, update it (and say why) rather than creating a second file for the same feature.

## How to fill in "Reason" correctly

Name the rejected alternative by what it actually was (e.g. "a real database with transactional locking" or "polling instead of a push update"), not "a simpler approach" in the abstract. If you can't name a concrete alternative you considered, you haven't done the comparison yet — go back and consider one before writing this section.

## How to fill in "Impact" correctly

Pick the single risk that matters most, not a list. State it so it's falsifiable later ("if the backend is ever horizontally scaled, the in-process lock stops providing a real guarantee" — not "there could be issues with scaling"). The handling must be concrete: either a specific mitigation already in the Decision section, or an explicit condition that forces a new decision to be recorded before the risk is allowed to materialize.
