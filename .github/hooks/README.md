# Copilot guardrails

`guardrails.json` registers a Copilot `preToolUse` hook. `protect-approvals.cjs` denies recognized direct editing tools and terminal commands that explicitly reference paths under `pipeline/approvals/`. It does not record decisions. After an explicit human approval or rejection in chat, the orchestrator records it with `.github/tools/orchestration_progress.py record-approval`; a human may also run that command directly from the CLI. The command appends the decision, UTC timestamp, and optional note. The separate `memory.json` hooks continue to operate unchanged.

Run the focused checks from the repository root with Node.js available:

```sh
node --test .github/hooks/protect-approvals.test.cjs
```

These are defense in depth, not a security boundary: indirect or encoded shell paths, other tools, symlinks, unrecognized tool names, and changes made outside Copilot can bypass the guard. The hook does not check phase prerequisites, validate approvals, detect secrets, or restrict agent writes by role; those remain agent instructions and human responsibilities. Hook configuration and scripts are themselves editable in the workspace; protect them and approval records with appropriate filesystem or enterprise controls when enforcement matters.

Use the Copilot session target in a trusted workspace with repository hooks enabled and Node.js on the execution host. Start a new session and verify denial using a disposable approval path; configuration and unit tests alone do not prove that the hook fires. Nonzero hook errors deny tool calls, but timeouts fall through to normal permissions. Cloud, remote, managed, and other harnesses may have different availability or restrictions. Never test by modifying a real approval record.