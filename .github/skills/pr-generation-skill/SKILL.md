---
name: pr-generation-skill
description: Use to draft the customer-standard pull request description and publish it through GitHub MCP after HG-5 approval. Primary skill of pr-generator-agent.
---

# PR Generation Skill

## Preconditions
- In pipeline mode, verification verdict PASS, required review evidence, and authorization to push must exist, otherwise `Verdict: BLOCKED`. HG-5 follows the PR artifact and is not a precondition for drafting it.
- Jira is optional. If feature N's `jira` field in `pipeline/state/orchestration-progress.json` contains a project-qualified ID, validate it against `[A-Z][A-Z0-9]+-\d+`; an empty field or bare number is not a blocker and has no Jira link. Do not invent a project key.
- In pipeline mode, `.github/CODEOWNERS` must exist. In standalone mode, draft from available evidence without waiting for verification, review, handoffs, or gates; mark missing evidence and approvals explicitly, and do not invent reviewers if CODEOWNERS is absent. Label the draft standalone, not ready to ship. Essential information about the change is still required.

## Build the PR
In pipeline mode, before writing the draft, inspect the selected branch, worktree and index and identify every approved feature change, including newly written files. Stage only those explicit paths, check the staged diff for unrelated work and secrets, commit with the required Jira prefix, push without force, and verify the remote head matches the reviewed and verified commit. If everything is already on the remote, verify the head without an empty commit. Block on unrelated staged content that cannot be kept out, a divergent branch, missing authorization, or evidence that does not cover the commit. The draft, later publication snapshot and HG-5 decision are local handoff evidence, not part of this preparation commit. Standalone drafting never stages, commits or pushes.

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
5. Return the draft path, title, repository, base and head branches, verified remote commit SHA, CODEOWNERS reviewers, and SHA-256 digest to the orchestrator. Do not create a PR during drafting. A standalone draft does not authorize publication.

## Publish after HG-5
Only on a separate pipeline invocation after the orchestrator records and verifies a fresh HG-5 approval, read the publication snapshot described in `pipeline/orchestration.md`. Verify the draft's SHA-256, title, repository, branches and reviewed remote head match the snapshot; confirm Phase 8 remains `awaiting_approval` and verification/review prerequisites still hold. The snapshot must precede the fresh approval and match its gate baseline. Do not edit the approved draft, even to update its HG-5 checkbox: the published body must be the exact approved file contents.
Use GitHub MCP to check for an existing PR with that head and base. If one already matches the approved title and body, return its URL; otherwise stop for human resolution. If there is none, use the GitHub MCP create-pull-request tool with the approved title and exact draft as the body. Request only CODEOWNERS-derived reviewers if the server supports reviewer requests, and report any not requested. If MCP is unavailable, the remote head is missing or differs from the verified changes, any approval or snapshot evidence is invalid, or the creation outcome is uncertain, return `BLOCKED`; check for an existing PR before retrying. Do not commit, push, use `gh pr create`, or update an existing PR.
never ask the human to open the GitHub form" rule. Also add "the agent runs publish N URL after confirming the PR exists.

## Handoff
Draft: `Verdict: READY | BLOCKED` and the handoff details above. Leave HG-5 unchecked in the draft; the separate approval record is authoritative. Publication: `PUBLISHED` with the PR URL and reviewer results, or `BLOCKED` with the reason.
