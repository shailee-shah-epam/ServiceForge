---
name: fidelity-mandate
description: The scope decision, the 1:1 fidelity mandate, feature-catalog format with six acceptance-criteria axes, and the fabrication traps.
---
# Specify - scope decision and feature catalog

## Scope decision (`specify/scope-decision.md`)
Merge | partial | full - **chosen, argued from Phase 1-2 evidence (size, coupling, dead code, dependency health), not delivery preference**; alternatives and why rejected. Everything downstream treats it as fact. Human signs it off inside Gate B.

## Fidelity mandate
- **Replicate the legacy 1:1 in function and views; only the stack changes.**
- **Anti-fabrication:** no invented screens, endpoints, conveniences. Where you are tempted to add "what the app probably needs", don't.
- **Anti-omission:** every capability in scope lands in exactly ONE feature. Dead-code exclusions never reach the catalog.
- Business language only: no layer names, no CRUD verbs ("Customer places an order", not "POST /orders inserts row").

## Catalog format: `specify/functional-requirements.md`
```
### FEAT-007 <business name>
Status: validated | Modules: <module dirs>
<one-paragraph business description>
Acceptance criteria (six axes - include every axis that applies; write "n/a - <why>" otherwise)
- FEAT-007.AC-01 [fields] ...
- FEAT-007.AC-02 [validations] ...   - [ui] - [data] - [errors] - [rules]
Source references
| Legacy file | Lines | What it shows |
```
Every AC cites legacy lines in the table. AC ids are stable; E2 reuses them verbatim.
Also write `specify/feature-module-map.md` (feature -> modules) - the bridge E2 depends on.

## Graded in BOTH directions
INVENTED (nothing in code) and MISSING (capability quietly dropped) are only found by comparing back to source. Sample both ways: claim -> code, and code entry points -> catalog.
