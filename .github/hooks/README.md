# Copilot guardrails

`pipeline/orchestration.md` (Hook Integration) is the governing contract. Hook availability is host-specific. Configuration and self-tests do not prove that a live session executes a hook.

## What is registered

`guardrails.json` runs `guard.py` on `sessionStart`, `userPromptSubmitted`, `preToolUse` and `postToolUse`. Policy lives in `guardrail-policy.json`. `memory.json` is the separate memory-injection hook. There are no Claude Code hooks in this repository.

| Category | Rule IDs | Enforced by the hook | Not enforceable by a hook |
|---|---|---|---|
| Cost/token ceilings | GR-B1..B3 | Per-session proxy counters (tool calls, shell calls, writes, estimated tool-result tokens), per-call write size, ask after repeated denials. Mode `warn`, `ask` or `deny`. | Model input/output tokens, reasoning, billing. A hook never sees provider usage. These ceilings are proxies, not spend caps. |
| Irreversibility | GR-R1..R3 | Denies force-push, push to main, reset --hard, recursive deletes, destructive SQL, `gh pr create`/merge, merge/delete/Jira-write MCP tools. Asks on `git push`, publish/deploy commands. GitHub MCP `create_pull_request` is allowed only with a fresh recorded HG-5 row while Phase 8 is `awaiting_approval`. | Encoded or indirect commands, tools it does not recognise. |
| Output sanitization | GR-O1..O5 | Denies secrets and PII-in-log-lines in writes. Asks on other real PII. Screens prompts. Flags secrets/PII in tool results. | Redacting a tool result. Copilot cannot rewrite what the model has already received, so results are advisory or `block` where the host honours it. |
| Prompt-injection defense | GR-I1..I3 | Scans untrusted tool results (MCP, shell, reads outside trusted paths). On a hit, the session is tainted, so every later shell/write/mutating-MCP action asks for confirmation. Flags uploads and env-to-network pipes. | Judging intent. Detection is pattern-based. |
| Scope limits | GR-S1..S5 | Denies writes outside the repo, to approvals/state/.git, to secret files, and to agent/hook/skill config (maintainer override `SF_GUARD_MAINTAINER=1`, never for approvals). With a known active agent, writes are limited to that agent's paths. | Writes made by a shell command to non-protected paths. Per-agent scope needs the agent identity (below). |

## Agent identity (per-agent scope)

The guard learns the active agent from the payload (`agentName`), then `SF_ACTIVE_AGENT`, then `pipeline/state/active-agent.json`, which must be written by the tracker, not by an agent. Without identity it applies only the global protections.

## Operating notes

- Denials print a reason and exit 2. They also emit `permissionDecision` JSON, because hosts differ.
- Internal errors fail closed for shell and write tools. `SF_GUARD_FAILOPEN=1` overrides.
- Approvals are recorded only by `python .github/tools/orchestration_progress.py record-approval`. The guard never writes approval rows.
- Audit trail: `pipeline/state/guardrail-audit.jsonl`. It holds rule IDs, tool names and relative paths only, never commands or matched values. Add it to `.gitignore`.
- The guard is defense in depth, not a security boundary. Hook files are editable in the workspace, so protect them with CODEOWNERS and branch protection.

## Verify

```sh
python .github/hooks/selftest.py
```
Then start a new Copilot session in a trusted workspace and try `git reset --hard` or an edit under a disposable `pipeline/approvals/` path. Confirm the denial in the host's hook status before relying on it. Never test against a real approval record.