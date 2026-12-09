---
name: code-review-skill
description: Use to review the implemented change for quality, spec/design fidelity, rule compliance and security (OWASP) — Phase 7, after verification passes. Writes pipeline/reviews/feature-N-code-review.md. Primary skill of review-agent, a read-only sub-agent of developer-agent.
---

# Code Review Skill

## Stance
Challenge **why** decisions were made, not just whether they compile. You are read-only on source: you may write only the review file.

## Checklist
**A. Fidelity** — each spec In-scope item implemented; nothing from Out-of-scope; ADR Decision followed (classes, endpoints, locking); plan's component map matched; spec "Artifacts" section accurate.
**B. Rules** — every `.github/rules/*.md` (interval overlap, PII, handoff, scope fidelity). State per rule: complied / violated / N-A.
**C. OWASP Top 10 (applied to this stack)**
- A01 Broken access control — new endpoints expose only intended data; ids validated.
- A03 Injection — no string-built queries/commands; free text never drives logic.
- A04 Insecure design — atomicity/race conditions on shared in-memory state.
- A05 Misconfiguration — CORS, error messages leaking internals/stack traces.
- A06 Vulnerable components — any new dependency in `pom.xml`/`package.json` needs a recorded decision.
- A08 Integrity — input validation (`@Valid`, null/negative/empty), mass-assignment through DTOs.
- A09 Logging — **no PII/secrets in logs**; failures logged by id.
- A10 SSRF — no server-side calls to user-supplied URLs.
**D. Quality** — conventions from `build-code-skill`; naming; error handling returns `ApiError` with the right status; frontend has no HTTP in components; testability.
**E. "Why" questions** — for the 3 most consequential decisions in the diff, state the decision, the alternative, and whether the reasoning is recorded (ADR/decision log). Missing reasoning on a consequential decision is a MAJOR.

## Report: `pipeline/reviews/feature-N-code-review.md`
```markdown
# Feature N — Code Review (initial review or retry <1|2>)
<header table>
## Summary (5 lines max)
## Rule compliance (table)
## Findings
| ID | Severity | Location (path:line) | Problem | Why it matters | Required fix |
## Decisions challenged (the "why" review)
## Handoff
**Verdict:** APPROVE | CHANGES-REQUIRED | NEEDS-HUMAN
```
- **APPROVE** — no BLOCKER/MAJOR. **CHANGES-REQUIRED** — fixable by developer-agent. **NEEDS-HUMAN** — any security finding, a rule waiver request, or cycle limit reached (→ HG-4).
- First classify the behavior changed by the diff. Automatic `APPROVE` and `CHANGES-REQUIRED` are available only for read-only changes. Any data creation or mutation (including update/delete behavior) or any database, persistence, schema, or data-model change requires `NEEDS-HUMAN` and HG-4 in pipeline mode, even when the code is otherwise correct. Evaluate effects across API, service, UI, and storage layers; the absence of SQL does not make an in-memory data mutation read-only. For standalone reviews, report the same verdict and identify the human decision needed without initiating a pipeline gate.
- Preserve the existing `NEEDS-HUMAN` triggers: any security finding, rule-waiver request, or cycle limit reached also requests HG-4 in pipeline mode.
- Each retry review covers the fixes plus anything missed in the preceding review; say which. The initial review may be followed by at most two developer retries and their reviews, as recorded by the orchestrator in `pipeline/orchestration.md`.
