---
name: arch-sections-e1
description: The nine as-is C4/architecture sections written in Phase 4, with the content and evidence each needs. One writer and one reviewer are parameterised over these.
---
# As-is architecture - nine sections (each its own review loop)

Files: `modernization/e1/document/architecture/NN-<name>.md` + `00-index.md`. Mermaid for diagrams. Every section: facts cited, absences stated, `Status: draft` (validator flips to `validated`).

| # | Section | Must contain | Primary evidence |
|---|---|---|---|
| 01 | business-context | purpose, actors, capabilities (link to FEAT ids) | catalog, entry points |
| 02 | system-context (C4 L1) | system boundary, external systems, protocols | graph terminal boundaries |
| 03 | containers (C4 L2) | deployable units, data stores, owned data, protocols | build files, configs, graph module edges |
| 04 | components (C4 L3) | internals per container, call structure | graph, domain model |
| 05 | tech-stack | languages, frameworks, versions, runtimes | dependency map, technology-context |
| 06 | security | authN/Z, secrets handling, findings carried from scan | security report, code |
| 07 | data | schema, flows, retention, migrations | domain model, compliance map |
| 08 | ci-cd | build, test, release, environments | pipeline files |
| 09 | cross-cutting | logging, errors, config, caching, i18n, observability | code, config |

Rules: diagrams render from the same facts as the prose; node names match code/ids; no section may be silently empty (write `Not found in source code`). `cross-section-reviewer` checks naming consistency across all nine and reports **0/100 if any section is absent**.
Use the adapter for the detected stack (see tech-adapters) to know where evidence lives.
