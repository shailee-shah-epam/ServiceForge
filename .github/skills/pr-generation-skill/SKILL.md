---
name: pr-generation-skill
description: Use to produce the customer-standard pull request description with Jira linkage, CODEOWNERS reviewers, and a structured body at pipeline/pr/feature-N-pr.md (Phase 8). Primary skill of pr-generator-agent.
---

# PR Generation Skill

## Preconditions
- In pipeline mode, verification verdict PASS and the required review evidence must exist, otherwise `Verdict: BLOCKED`. HG-5 follows the PR artifact and is not a precondition for drafting it.
- Jira is optional. If feature N's `jira` field in `pipeline/state/orchestration-progress.json` contains a project-qualified ID, validate it against `[A-Z][A-Z0-9]+-\d+`; an empty field or bare number is not a blocker and has no Jira link. Do not invent a project key.
- In pipeline mode, `.github/CODEOWNERS` must exist. In standalone mode, draft from available evidence without waiting for verification, review, handoffs, or gates; mark missing evidence and approvals explicitly, and do not invent reviewers if CODEOWNERS is absent. Label the draft standalone, not ready to ship. Essential information about the change is still required.

## Build the PR
1. **Title:** `[<JIRA-ID>] <imperative summary, ≤70 chars>` when a valid Jira ID is present; otherwise omit the prefix.
2. **Reviewers:** run `git diff --name-only <base>...HEAD`, match each file against `.github/CODEOWNERS` (last matching pattern wins), list the union of owners and which paths they own. Never invent a handle.
3. **Jira link:** When a valid Jira ID is present, query `jira_get_issue` if the Jira MCP tool is available and use a user-facing browse URL it returns. If MCP is unavailable or returns no browse URL, use `${JIRA_BASE_URL}/browse/<ID>` when the env var is set; otherwise keep the literal placeholder and flag it in Open questions. MCP availability is not a blocker. Never use a Jira REST API `self` URL as the browse link. When no valid project-qualified ID is present, omit the link and Jira checklist item.
4. **Body** (exactly this structure):
```markdown
# [<JIRA-ID>] <title> (omit prefix without an ID)
**Jira:** <link> (omit without an ID) | **Feature spec:** pipeline/features/... | **Branch:** <branch>

## Summary
<3 lines: what and why, in business terms>

## What changed
| Area | Files | Change |

## Design & decisions
<link ADR, design review verdict, key decisions (one line each)>

## Testing
<verification verdict; table of DoD items → test → result; commands to reproduce>

## Review
<code-review verdict, waivers (if any)>

## Reviewers (CODEOWNERS)
| Owner | Paths |

## Checklist
- [ ] Spec Definition of Done all PASS
- [ ] No PII/secrets in diff   - [ ] Rules in .github/rules/ respected
- [ ] Required prior gates recorded; conditional gates recorded when triggered
- [ ] Jira ticket linked (only when an ID is present)
- [ ] HG-5 approved before shipping

## Approvals
<copy of the approvals log table>
```
5. Do **not** run `git push` or `gh pr create`. Pipeline shipping is the orchestrator's job after HG-5; a standalone draft does not authorize shipping.

## Handoff
`Verdict: READY | BLOCKED`, plus the exact `gh pr create --title "..." --body-file pipeline/pr/feature-N-pr.md --reviewer ...` command the orchestrator will run after HG-5. Leave HG-5 unchecked until its decision is recorded.
```
