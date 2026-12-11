---
name: tech-adapters
description: Stack adapters that refine where evidence lives and how to read it (Java, .NET, C/C++, Delphi). Selected after inventory from technology-context.md; never replace the generic workflow or validation rules.
---
# Technology adapters

Selected AFTER inventory, from `e1/scan/technology-context.md` (`Adapter: <name> | Detection: confirmed|partial|unknown`). An adapter refines **how evidence is collected and read** for the stack. It never replaces the workflow or the validation rules. **Source stack and target stack stay independent** - an adapter describes the source only.

Validators do NOT load adapters (checkers stay evidence-only).

## Adapter template (copy to `adapters/<stack>.md`, one per stack)
- Where entities live (ORM mappings, DDL, migrations) - Where transactions open/commit - Entry-point idioms - Config/DI wiring - Test conventions & commands - Build/lint/test commands - Common false-positive dead-code sources - PII capture idioms.

## Java (example)
Entities: `@Entity`, `hbm.xml`, MyBatis mappers, Flyway/Liquibase. Transactions: `@Transactional`, `TransactionTemplate`, `begin()/commit()`. Entry points: `@RestController`, `@Scheduled`, `@KafkaListener`, `main`, servlet mappings in `web.xml`. DI: Spring `@Autowired`/XML beans - **interface calls are INFERRED/AMBIGUOUS in the graph; read bean wiring before claiming a path**. Dead-code FP: reflection, Spring bean names in XML, `@EventListener`. Build: `mvn -q test` / `./gradlew test`.
