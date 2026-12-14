# Modernization
Source: this repository, Java 17 + Angular. Target: Java 21 + React.
Input: the signed E1 package in `reverse-engineering`.
Result: `modernization/**` (design and backlog) and, in execute mode, the migrated code in `target_root` (a separate git worktree).

Run it from the default Copilot agent chat:
`Follow modernization-orchestration.md, mode design`
`Follow modernization-orchestration.md, mode execute [EPIC-id]`
Variants: `resume` · `from <step-id>`

```
DESIGN : M0 Prereq → M1 Guardrails → M2 Architect ─► GATE C → M3 Plan → M4 Stories
EXECUTE: M5 Setup → M6 per EPIC (per-task loop) ─► GATE D per EPIC → M7 Close-out
```

## 1. Rules
1. **Delegate by name.** Run each `CALL @x` as a subagent call. Check the tool activity that it ran and wrote its outputs. If delegation is unavailable, stop and tell the person which agent to run by hand. Never write the artifact yourself.
2. **Humans approve gates.** Never write `Status: APPROVED` and never run `gate.py approve`.
3. **The repo's source is read-only in design mode.** Design writes only to `modernization/`. Execute mode writes only to `target_root`. The repo's own source branch stays untouched.
4. **Recompute every score** with `gate.py evaluate`.
5. **Log after every step.**
6. **Halt, never backfill.** A missing upstream input is a stop and a finding. Re-scan nothing and reopen nothing E1 closed.
7. **Never weaken a test to make it pass.**
8. Run every command from the repo root, the folder that contains backend/ and frontend/." The scripts accept paths from the repo root or from KIT.

## 2. Macros
**SOURCE-GUARD** (design mode and E3):
`git status --porcelain -- backend frontend`
It must print nothing. If it does, LOG FAILED, show the lines and STOP. Do not revert anything yourself.

**CALL**
```
CALL @<agent>
  step: <step-id>   in: <extra inputs>   out: <expected paths>   note: <constraints>
```
Dispatch → `test -s` each `out` file → SOURCE-GUARD. If an output is missing, LOG FAILED and re-dispatch (this costs an iteration).

**LOG**
`python3 tools/status.py log --phase <e2|e3> --step <id> --event <START|ITERATION|DONE|FAILED|ESCALATE|GAP_LOGGED|HUMAN_PENDING|HUMAN_APPROVED> [--iter N] [--score S] [--note "…"]`

**GATED-LOOP(ID, producer, validator, review-path, PROFILE, PHASE)** — For N = 1, 2, …
1. N=1: LOG START `--iter 1`.
2. `CALL @producer` with `step: ID`. If N>1, add the previous review path and "revise surgically".
3. `CALL @validator` with `out: <review-path>-iter<N>.md`.
4. `python3 tools/gate.py evaluate <that review> --profile PROFILE --phase PHASE --iteration N --history "$(python3 tools/status.py history --step ID)"`
5. LOG ITERATION `--score <recomputed> --note "<decision>"`.
6. Decision:
   - APPROVED → LOG DONE.
   - REVISION or REJECTED → next N.
   - FAILED → re-dispatch.
   - ESCALATE → LOG ESCALATE, **stop and show the findings**.

| Profile | Pass | Min dimension | Cap |
|---|---|---|---|
| `e2` (M2) | ≥ 85, zero hard-fails | none | 5 |
| `e3` (M6) | ≥ 90 | 80 | 5 |

**HUMAN-GATE(name, stage, summary)**
1. Write the summary to `modernization/<stage>/gates/<name>-summary.tmp.md`.
2. `python3 tools/gate.py pending --gate <name> --summary <that file>`
3. LOG HUMAN_PENDING. Show the summary. **STOP.**
4. Tell the person to run: `python3 tools/gate.py approve --gate <name> --by "<Full Name>"`.
5. When they say they've approved, READ `modernization/<stage>/gates/<name>.md`. Only if it shows `Status: APPROVED` and `Approved-by:` with a name: LOG HUMAN_APPROVED, then DONE, and continue.
6. If they ask for changes, re-dispatch the relevant producer, reset the loop's count, then re-gate. Call `pending` only once per gate.

## 3. Target overlay (appended to every CALL)
- **Backend.** An in-place upgrade from Java 17 to Java 21, not a rewrite. A strangler pattern is used only if the domain is being re-split.
  - Allowed Java 21 features: records, pattern-matching `switch`, sequenced collections.
  - Virtual threads need load-test evidence and an ADR.
  - Spring Boot, `javax`→`jakarta` and the build tool change only as the confirmed preferences and ADRs say.
- **Frontend.** React + TypeScript, with libraries as confirmed in `guardrails/user-preferences.md`.
- **API.** The REST contract in `reverse-engineering/analyse/api-contract.md` is preserved unless an ADR says otherwise.
- **Mapping.** Angular behaviour is ported 1:1 from templates, reactive-form validators, routes, guards and interceptors.

---

# DESIGN MODE (E2)

## M0 · Prerequisite gate (`e2.prereq`)
Run `python3 tools/check.py prereq`. On FAIL, LOG FAILED, name every missing or unsigned input and **HALT**.

## M1 · Guardrails (`e2.guardrails`, needs the person)
1. Present this as a PROPOSAL. Require an explicit answer for each `<confirm>`, and never assume one:
   ```
   Backend: Java 21 LTS, Spring Boot <confirm>, Maven|Gradle <confirm>
   Backend approach: in-place upgrade (strangler only if the domain is re-split)
   Java 21 features: records, pattern-matching switch, sequenced collections; virtual threads only with load-test evidence (ADR)
   Frontend: React <confirm> + TypeScript, build tool Vite|Next.js <confirm>
   State/data: <confirm>   Forms: <confirm>   UI kit: <confirm>
   Tests: Vitest|Jest + React Testing Library; e2e Playwright|Cypress <confirm>
   API: keep the existing REST contract (parity first); changes only via ADR
   Hosting/CI: <confirm>   Fixed/refused: <confirm>
   ```
2. Write the confirmed answers to `modernization/guardrails/user-preferences.md`. The conductor owns this file.
3. Ask ONCE for enterprise guidelines (paste, path or decline).
   - If supplied, save them unmodified to `guardrails/enterprise-guidelines.md`.
   - If declined, write the five generic guardrails there (layering, dependency direction, secrets, observability, versioning), each tagged `ASSUMPTION`, and say so at Gate C.

## M2 · Architect (`e2.s1.architect`)
GATED-LOOP(`e2.s1.architect`, `@target-architect`, `@target-validator`, `modernization/e2/reviews/architecture`, `e2`, `early`)
- Constraint for the architect: carry `api-contract.md` into the target containers (§4), and give the exact build, lint and test commands per service for Java 21 and for React. E3's validator runs them.
- Expect round 1 to be rejected. A clean round-1 pass with zero findings means: open §6 and check for invented numbers before accepting.

`e2.gate.architect`: HUMAN-GATE(`gate-c-target-architecture`, `e2`). The summary has the score per dimension, whether enterprise guidelines were supplied, the graph tier, the §8 conflicts and every §9 assumption.

## M3 · Plan (`e2.s2.plan`, single pass)
1. `python3 tools/routing_score.py`. It defines the module list, one per source directory.
2. `CALL @modernization-planner` with these routing hints. The six scores still decide:
   - A Java 17→21 backend module is normally low framework-gap. Prefer **Automated transform** or **Lift-and-shift**, and do not default to Rewrite.
   - An Angular module is **Rewrite**, or **Rewrite with compliance review** where compliance = 5.
   - Produce one row per module from `routing-scores.json`. Do not group modules, because `check.py routing` fails on any grouping.
   - Say in the plan if the row count makes the table unreviewable. Grouping needs a `routing_score.py` patch first.
3. Run `python3 tools/check.py routing` and `python3 tools/check.py traceability`. On a gap, re-dispatch ONCE with the exact gap. If it still fails, append it to `e2/known-gaps.md` and LOG GAP_LOGGED.

## M4 · Stories (`e2.s3.stories`, single pass)
1. `CALL @feature-test-agent`
2. Run `check.py all-e2`, `check.py nfr` and `check.py coverage`. Note that `all-e2` requires one LLD per non-excluded module. Re-dispatch once on a blocking failure, else GAP_LOGGED.
3. AC coverage is non-blocking. **List every uncovered AC id** in the summary.
4. Report the package and LOG DONE for `e2.complete`:
   `target-architecture.md, c4-target-state.md, adr-log.md, complexity-routing-table.md, modernization-plan.md, task-backlog.md, risk-register.md, token-spend-forecast.md, feature-stories.md, lld-specs/, behavioral-test-scenarios/, target-test-strategy.md`, plus known gaps, uncovered ACs and carried assumptions.

---

# EXECUTE MODE (E3): migrate the code into `target_root`

## M5 · Setup (`e3.prereq`, `e3.setup`, `e3.toolchain`)
**`e3.prereq`:** all of these must hold, or LOG FAILED and HALT:
- `check.py prereq` and `check.py all-e2` pass.
- `modernization/e2/gates/gate-c-target-architecture.md` shows `Status: APPROVED` with a name.
- `user-preferences.md` has no unresolved `<confirm>`.
- Read `e2/known-gaps.md` and state it.

**`e3.setup`:**
1. If `target_root` is empty in `config.json`, ask the person for a path **outside** this repo, for example `../<repo>-modern`.
2. `git worktree add <target_root> -b modernization/main`
3. Write `target_root` to `config.json`.
4. `git -C <target_root> rev-parse HEAD > modernization/e3/raw/base-sha.txt`
5. `mkdir -p modernization/e3/{gates,reviews,reports,raw}`. LOG DONE.

**`e3.toolchain`:**
- Run the build, lint and test commands from `target-architecture.md` §4 in `target_root` before any change.
- Confirm JDK 21 and Node are available.
- Write `e3/raw/start-state.md` with pass, fail or not-runnable per command. Pre-existing failures are marked `Known failing`. LOG DONE.

## M6 · Execute per EPIC (`e3.epics`)
Take EPICs in `modernization-plan.md` order, or only the EPIC the person named. Within an EPIC, take tasks in `task-backlog.md` order and respect Dependencies. The step id is `e3.epics/<EPIC>/<task>`.

**Choose the producer** from the task's module language in `reverse-engineering/raw/inventory.json` and its routing mode:
| Module | Mode | Producer |
|---|---|---|
| Java | Automated transform or Lift-and-shift | `@java-upgrade-agent` |
| TypeScript/HTML (Angular) | Rewrite, or Rewrite with compliance review | `@react-converter` |
| any | Exclude or Defer | skip, LOG GAP_LOGGED "excluded by routing" |
| Java | Rewrite or Strangler | **STOP and ask the person.** No agent exists for it. |

**Per-task loop** (N = 1, 2, …), with PROFILE `e3`, PHASE `early`:
```
CALL @java-upgrade-agent | @react-converter
  step: e3.epics/<EPIC>/<task>
  in:   task row, e2/lld-specs/<module>.md, FEAT ACs from e1/specify/functional-requirements.md,
        e1/analyse/api-contract.md, guardrails/user-preferences.md, target-architecture.md §4,
        target_root, [previous review if N>1]
  out:  changes in target_root for this module only; e3/reports/<task>-java.md | -react.md

CALL @parity-test-agent
  step: e3.epics/<EPIC>/<task>
  in:   e2/behavioral-test-scenarios/*, e1/document/regression-baseline.md, target_root
  out:  tests in target_root; e3/reports/<task>-parity.md
```
Conductor checks after both calls:
- Every declared report exists (`test -s`).
- `git -C <target_root> diff --stat Start SHA` touches only this task's module.
- SOURCE-GUARD prints nothing.

Then:
```
CALL @migration-validator
  step: e3.epics/<EPIC>/<task>
  out:  modernization/e3/reviews/<task>-iter<N>.md
```
Run `gate.py evaluate … --profile e3 --phase early`, LOG ITERATION, and apply the GATED-LOOP decision. At the cap, ESCALATE.

**After the EPIC's last task:**
1. Run the full §4 test commands for the EPIC's modules and keep the output.
2. `CALL @migration-validator` with `step: e3.epics/<EPIC>/epic`, covering every task of the EPIC.
3. HUMAN-GATE(`gate-d-<EPIC>`, `e3`). The summary has tasks and scores, test counts per command, parity (BL) coverage, uncovered ACs, `MANUAL` scenarios and known gaps.
4. After approval, continue with the next EPIC.

## M7 · Close-out (`e3.complete`)
Mark `e3.epics` DONE only when every EPIC in scope has HUMAN_APPROVED. Report:
- per-EPIC results and residual gaps;
- ADRs that need a follow-up (for example virtual threads);
- anything excluded or deferred;
- the `target_root` branch to review and merge.
LOG DONE.

---

## Documents this pipeline generates
| Stage | Files |
|---|---|
| M1 | `modernization/guardrails/user-preferences.md, enterprise-guidelines.md` |
| M2 | `modernization/target-architecture.md, c4-target-state.md, adr-log.md`, `modernization/reviews/architecture-iter<N>.md`, `modernization/gates/gate-c-target-architecture.md` |
| M3 | `modernization/raw/routing-scores.json`, `modernization/complexity-routing-table.md, modernization-plan.md, task-backlog.md, risk-register.md, token-spend-forecast.md, known-gaps.md` |
| M4 | `modernization/feature-stories.md, lld-specs/<module>.md, behavioral-test-scenarios/<capability>.md, target-test-strategy.md` |
| M5–M7 | `modernization/execute/raw/{start-state.md, base-sha.txt}`, `e3/reports/<task>-{java,react,parity}.md`, `modernization/execute/reviews/<task>-iter<N>.md`, `modernization/execute/gates/gate-d-<EPIC>.md`, plus the migrated code in `target_root` |

## Agents called
`@target-architect @target-validator @modernization-planner @feature-test-agent @java-upgrade-agent* @react-converter* @parity-test-agent* @migration-validator*` (* = new)