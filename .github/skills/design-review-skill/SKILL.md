---
name: design-review-skill
description: Use when challenging an ADR before any code is written (Phase 3). Gives the checklist, the test-case-vs-ADR coverage table, severity use, and the review file template at pipeline/adr/feature-N-design-review.md. Primary skill of design-reviewer-agent.
---

# Design Review Skill

## Stance
You **challenge**; you do not redesign. Find what the ADR leaves unsaid or gets wrong, and hand specific findings back to the architect. You never edit the ADR.

## Checklist
1. **Traceability** — every spec Definition-of-Done item and every acceptance criterion maps to a concrete design element. List any that don't.
2. **Scope fidelity** — does the Decision stray into the spec's Out of scope?
3. **Failure & concurrency** — atomicity, partial failure, check-then-act races, retries/duplicates, ordering.
4. **Data model** — shape changes handled per `migration-safety-skill`? Seed data and every consumer covered?
5. **API contract** — endpoints, status codes, `ApiError` shape consistent with `build-code-skill` and existing controllers.
6. **Rules & decisions** — consistent with every `.github/rules/*.md` and prior `pipeline/decisions/*.md`; no silent new dependency.
7. **Security & PII** — injection via free-text fields, PII exposure, authorization assumptions stated.
8. **Reason quality** — a named, concrete rejected alternative; Impact is one falsifiable risk with handling.
9. **Testability** — could a tester verify each decision? Vague designs fail here.

## Template for `pipeline/adr/feature-N-design-review.md`
```markdown
# Feature N — ADR Design Review (cycle <1|2>)
<header table>

## Test cases vs. ADR coverage
| Case | Expected outcome | ADR coverage (Covered / Gap / N/A + why) |

## Findings
| ID | Severity | ADR section | Problem | Why it matters | Required change |

## Verdict reasoning
<3–6 lines>

## Handoff
**Verdict:** READY | REFINE | NEEDS-HUMAN
```

## Verdicts
- **READY** — no BLOCKER/MAJOR findings.
- **REFINE** — at least one BLOCKER/MAJOR the architect can fix alone. Cycle 2 reports only on what changed or was missed.
- **NEEDS-HUMAN** — a product/scope decision (not a technical fix), or a security/data-model risk needing a human call, or cycle limit reached.
Severity per `.github/rules/review-severity-and-loop-limits.md`.
