---
name: domain-extraction
description: How to extract entities, aggregates, bounded contexts, business rules and the glossary from legacy code, with the evidence each requires.
---
# Domain extraction (Phase 2)

Output tree: `modernization/e1/analyse/domain-model/` -> `entities.md`, `aggregates.md`, `bounded-contexts/<context>.md`, `context-map.md`, `business-rules.md`, `glossary.md`.

| Extract | Good looks like | Evidence |
|---|---|---|
| Persistence entities | EVERY entity, EVERY field: type, nullability, default, key/index/FK | schema DDL or ORM mapping, `file:Lstart-Lend` |
| Aggregate boundaries | **transaction/consistency boundaries, not folders** | the code that opens and commits the transaction |
| Bounded contexts | one file per context + a context map of relationships | modules and tables the context actually owns |
| Business rules | validation/invariant rules in **business language** | the specific **branch** that enforces it, not an identifier name |
| Glossary | code identifier -> business term | both names and where each appears |

## Traps (each is a rejection)
- Bounded contexts drawn along folders. Test: do the tables/transactions agree with the folder split?
- Rules paraphrased from method names. Open the branch; quote its line range.
- A field missing from an entity (validator caps accuracy at 60). Re-count columns against the DDL.
- Schema invented from a DTO. DTO != persistence entity; cite the mapping.
Use `python3 tools/codegraph.py neighbours <symbol>` to see who calls a service; the graph tier changes how strongly you may word coupling claims.
Where nothing is found: `Not found in source code (searched: ...)`.
