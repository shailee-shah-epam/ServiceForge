# Copilot guardrails

Read `pipeline/orchestration.md`'s Hook Integration section for the governing pipeline contract. Hook availability is host-specific; configuration and script tests do not prove that a live session executes a hook.

## Configured hooks

- `guardrails.json` registers `protect-approvals.cjs` on Copilot `preToolUse`. It blocks recognized direct editing tools and terminal commands that explicitly reference paths under `pipeline/approvals/`; it does not record decisions. The orchestration tracker is the canonical approval recorder after explicit human input.
- `memory.json` describes memory prompt-injection and post-turn hooks. Check the host's hook discovery/status before relying on them.

## Other scripts

`prompt_guard.py`, `write_guard.py`, `destructive_guard.py`, `ship_guard.py`, and `eslint_autofix.py` have standalone self-tests but are not registered by the configurations above. Follow their intended policies manually unless an applicable host configuration is added and live execution is verified. In particular, do not register `prompt_guard.py`'s approval-writing behavior as-is: pipeline approvals must be recorded through `.github/tools/orchestration_progress.py record-approval`. `write_guard.py`/`ship_guard.py` also expect `pipeline/state/active-feature.json`, and `ship_guard.py` expects HG-6/Phase 10; these conflict with the current orchestration tracker and HG-1–HG-5, Phase 1–8 contract. Do not use them to authorize pipeline writes or shipping until reconciled.

`eslint_autofix.py` is conditional on frontend ESLint being installed and configured. A skipped autofix is not a substitute for normal build, lint, or test verification.

Run the focused checks from the repository root with Node.js available:

```sh
node --test .github/hooks/protect-approvals.test.cjs
```

These are defense in depth, not a security boundary: indirect or encoded shell paths, other tools, symlinks, unrecognized tool names, and changes made outside Copilot can bypass the guard. The hook does not check phase prerequisites, validate approvals, detect secrets, or restrict agent writes by role; those remain agent instructions and human responsibilities. Hook configuration and scripts are themselves editable in the workspace; protect them and approval records with appropriate filesystem or enterprise controls when enforcement matters.

Apply the current shipping contract manually: pipeline Phase 8 preparation commits/pushes only explicitly approved reviewed/tested feature paths to the selected remote branch before drafting, preserving unrelated dirty work and verifying the prepared remote SHA. Never force push or bypass hooks. HG-5 then approves the exact draft/target/head snapshot; the separate post-approval GitHub MCP publication invocation must not commit/push or edit the approved draft. `finish N 8 READY` leaves `awaiting_approval`; only confirmed PR creation with a URL recorded by `publish N https://github.com/owner/repo/pull/number` completes progress. No currently documented hook proves these conditions were enforced.

Run the standalone guardrail checks from the repository root when hook behavior or configuration changes:

```sh
python .github/hooks/selftest.py
node --test .github/hooks/protect-approvals.test.cjs
```

Use the Copilot session target in a trusted workspace with repository hooks enabled and Node.js on the execution host. Start a new session and verify denial using a disposable approval path; configuration and unit tests alone do not prove that the hook fires. Nonzero hook errors deny tool calls, but timeouts fall through to normal permissions. Cloud, remote, managed, and other harnesses may have different availability or restrictions. Never test by modifying a real approval record.