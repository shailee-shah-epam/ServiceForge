# Rule: PRs are owner-routed and structured

## Why this exists
Jira links provide traceability when available, and the right reviewers keep a PR from waiting unnoticed.

## The rule
- A Jira ticket is optional. When a project-qualified Jira ID is supplied, it must match `[A-Z][A-Z0-9]+-\d+` (e.g. `SF-123`); in pipeline mode the orchestrator stores it in the feature's `jira` field in `pipeline/state/orchestration-progress.json`. Standalone agents do not update progress. An absent ID or a bare number such as `213` is not a project-qualified ID and must not block a phase; leave the `jira` field empty for new features, and treat any existing bare number only as an unlinked reference. Never invent a project key or Jira link.
- With a project-qualified Jira ID, use branch name `<JIRA-ID>-feature-N-<slug>` and prefix commit messages and the PR title with `[<JIRA-ID>]`. Without one, use `feature-N-<slug>` and omit the Jira prefix. Use the feature number and slug from the feature spec; a bare number is not a Jira ID.
- The PR description follows `.claude/skills/pr-generation-skill/SKILL.md`: summary, Jira link, what changed, why (ADR), how it was tested (verification), risk summary, reviewers, checklist, approvals.
- **Reviewers come from `.github/CODEOWNERS`** matched against the changed files — never guessed.
- When a Jira ID is present, use a user-facing browse URL returned by `jira_get_issue` when that Jira MCP tool is available. If MCP is unavailable or returns no browse URL, use the `JIRA_BASE_URL` environment variable; if unset, write `${JIRA_BASE_URL}/browse/<ID>` literally and flag it. MCP availability is not a blocker. Never use a Jira REST API `self` URL or invent a URL. Without an ID, omit the Jira link.
- In pipeline mode, no PR is created until HG-5 is approved. A standalone PR draft does not authorize creating a PR or imply any approval.
