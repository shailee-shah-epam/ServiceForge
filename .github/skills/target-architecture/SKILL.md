---
name: target-architecture
description: E2 Step 1 - the nine-section target architecture, per-component NFR budgets, C4 target views, ADR log format, guardrails/preferences, and the three-way claim classification.
---
# Target architecture (E2 Step 1)

## Three-way classification - tag every statement
**Confirmed fact** (cite E1 corpus or code graph) - **Target intention** (a to-be decision, no legacy citation expected, but it must trace to a fact, a guideline or a user preference) - **ASSUMPTION** (gap in inputs; marked, logged, carried forward). An assumption labelled as fact is INCORRECT. Never manufacture a citation to satisfy the evidence rule.

## Guardrails
`modernization/guardrails/user-preferences.md` (orchestrator-owned, captured explicitly - target stack, hosting, fixed constraints) and `enterprise-guidelines.md`. Guidelines present = **binding constraints**, design checked against them section by section; never invent guideline content as sourced. Absent = ask once (inline / path / decline); on decline use five generic guardrails (layering, dependency direction, secrets, observability, versioning), each **tagged ASSUMPTION**, logged and stated at the human gate. Guardrail vs preference conflicts are **surfaced in §8, never resolved silently**: hard organisational rule -> guardrail wins; soft default -> preference wins; say which case applies.

## `e2/target-architecture.md` - nine sections
§1 Vision & Drivers - §2 Scope & Constraints (**three provenance facts: graph evidence tier, skill/adapter file used, whether guidelines were supplied**) - §3 Target Context - §4 Target Containers (per service: responsibility, owned data, tech choice WITH rationale, **exact build, lint and test commands**) - §5 Cross-Cutting (every inherited finding from the security baseline addressed; never carry a known CVE as a neutral decision) - §6 NFR Budgets (**per component, not system-wide; every baseline NFR id appears; NEEDS-EVIDENCE -> a relative budget with the marker kept, never a number**) - §7 Compliance & Data (per scoped service: isolation, residency, PII handling pattern for EVERY `PII-` flow; "handled generically by the platform" is not sufficient) - §8 Guardrail Conflicts - §9 Assumptions & Open Questions.
Place boundaries where coupling is weakest in the graph; high-coupling symbols are the evidence for a split. Do not choose the stack you know first and justify after.

## `e2/c4-target-state.md`
Level 1 context, Level 2 containers (protocols, owned data), Level 3 components. Mermaid. **Each level carries a traceability table:** `| Target element | Legacy counterpart | Evidence |`. No legacy counterpart = **new scope**; argue for it explicitly. Names identical to §4 and the ADR log or it is a hard fail.

## `e2/adr-log.md` (append-only)
`### ADR-007 <title>` - Status - Context (the force that made it necessary, not a restatement of the decision) - Decision (one unambiguous sentence) - Alternatives considered (>= 1, with why rejected) - Consequences (costs AND what it forecloses). A rejected draft revises the design, not the record; a reversal is a new ADR that supersedes the old. An ADR that could not have gone the other way is a description, not a decision.

## Mechanical self-check before reporting
`python3 tools/check.py nfr` must PASS (every NFR present, markers kept, no invented numbers, every PII flow in §7).
