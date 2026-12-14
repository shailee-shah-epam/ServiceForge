# Rule: severity scale for challenges, and hard limits on refine loops

## Severity (used by design-reviewer-agent, review-agent, tester-agent, risk-assessment-agent)
| Severity | Meaning | Effect |
|---|---|---|
| **BLOCKER** | Breaks a spec Definition-of-Done item, a rule, security (OWASP), data integrity, or PII/secret handling | Must be fixed; verdict cannot be READY / APPROVE / PASS |
| **MAJOR** | Likely defect, maintainability or design weakness that will cost real effort later | Fix, or record an explicit human-accepted waiver |
| **MINOR** | Style, naming, small clarity issue | Optional; never loops the pipeline |

Every finding states: ID, severity, location (`path:line` or ADR section), what is wrong, why it matters, and the concrete fix.

## Loop limits (prevents endless agent ping-pong)
| Loop | Max cycles | On exceeding the limit |
|---|---|---|
| Design Review → Design Architect (3 → 2) | 2 | Escalate to human at HG-2 |
| Review → Implementation (7 → 5) | 2 | Escalate to human at HG-4 |
| Verification → Implementation (6 → 5) | 2 | Escalate to human; re-planning may be needed |
| Risk NO-GO → earlier phase | Human decides | Human names the phase to return to |

The orchestrator counts cycles in `pipeline/state/active-feature.json` (`loops`). A challenge phase must not re-raise a MINOR finding in a later cycle, and must not invent new BLOCKERs on unchanged code — only report on what changed or what it missed, and say which.
