# DEV-340: Safe parallel AI build orchestration

> **Cycle:** DEV-340  
> **Status:** ✅ Shipped  
> **Target version:** 0.0.7  
> **Type:** story  
> **Interview:** required  
> **Tracker:** [sky2464/Agtoosa#275](https://github.com/sky2464/Agtoosa/issues/275)

---

## Interview

### Found without asking

- `agtoosa build DEV-n --dispatch --parallel N` (DEV-281) already runs work packages in parallel, one git worktree each, when an agent command is configured. It holds back packages that are coupled in the code graph and logs why, stops a run that changes files outside its package, runs the test command, `graph build` and `review --strict`, merges in dependency order and ticks the spec from the orchestrator.
- `agtoosa lane plan|create|status|merge` (DEV-236) is the path for people and hosts that start the agents themselves. `lane merge` merges the branches with no ownership, test or architecture check. This is the main safety gap.
- No spec in `docs/specs/` has work packages, and `/ag-plan` never writes them, so neither path is used in practice. The reader in `agtoosa/workflow/spec_model.py` knows only the bullet form `- **WP-1**: title | files: ... | depends: ...`.
- `--parallel` already means "how many runs at once" and needs `--dispatch`. This story keeps that meaning.
- Lanes live in `.agtoosa/lanes/`, which is ignored by git. They stay there instead of moving next to the repository.
- Without worktrees, `--dispatch` stops with an error, and `lane create` prints a fallback message with different wording.
- Kiro `tasks.md` import and export (DEV-240) keeps task text and ticks and drops dependencies.
- `agtoosa roles` (DEV-182) already has role names and the tiers fast, standard and deep. Packages use those instead of a second set.

### Legacy review (AgToosa-legacy at 3f0ea7a)

| Legacy doc | Kept | Fixed here |
|---|---|---|
| `AgToosa_Orchestration.md` | capability inventory, disjoint ownership per wave, evidence per lane, one writer for the Master-Plan, one exact fallback line | it was instructions only, with no checker |
| `AgToosa_Worktree.md` | no `.env` or secrets in a lane, check each branch before merging, clean up only after acceptance | every git step was manual, and only file overlap counted, not imports or calls |
| `AgToosa_Specialists.md` | role and model tier per package | lanes did not carry them |
| `SPEC-FORMAT.md` 3.4 | the work-package table | nothing checked it |

### Assumptions

- **Assumptions accepted by the person:** "ok" (Navid, 2026-12-30, after Claude listed the main ones and asked for an OK or changes)
- A story with one package, or none, builds exactly as today.
- When packages cannot run in parallel, "sequential" means one at a time in lanes. When lanes are not possible at all, it means the ordinary one-task loop, `agtoosa build DEV-n`. No agent is started in the main folder.
- A failed lane is kept for inspection. Worktrees are removed only with `--cleanup`, after a merge.

## 1. Goal Contract

- Outcome: Every planned story says which parts can be built at the same time, and no parallel result reaches the main tree without passing an ownership check, its own test and the architecture gate, whichever way the agents were started.
- Success proof: `python -m pytest tests/test_parallel_lanes.py -q` passes with a fixture story of three packages, and `agtoosa plan check-parallel --all` reports every open story.

## 2. Acceptance Criteria

- **AC-1**: A spec can carry a `## Work Packages` table with id, depends_on, owned_files, verification, role and tier. `agtoosa plan check-parallel DEV-n` rejects overlapping `owned_files` that are not ordered and names both packages and the path. The bullet form still works.
- **AC-2**: Two packages that share no file but are coupled in the graph are put in separate waves. The command output and the lane log both show the reason.
- **AC-3**: Two packages that are disjoint and not coupled build in separate worktrees in the same wave, merge in dependency order, and leave `agtoosa review --strict` green on the main tree.
- **AC-4**: `agtoosa lane merge` refuses a lane that changed a file outside its `owned_files` or has uncommitted changes, and keeps its worktree.
- **AC-5**: `agtoosa lane merge` refuses a lane whose `verification` command or `agtoosa ci review` fails. No later wave is merged, and the output lists the packages merged so far.
- **AC-6**: With no worktree support, a dirty main tree or no configured agent, the run logs exactly `Parallel lanes ran sequentially: <reason>.`, starts no agent in the main folder, and prints the next one-task command. The exit code is 0.
- **AC-7**: A lane that changes `docs/Master-Plan.md`, `docs/plan/plan.json` or `docs/specs/` is refused. Status and ticks change only on the main tree, after the merge.
- **AC-8**: No `.env` file, credential or untracked file is copied into a lane. `agtoosa lane create` writes one handoff pack per lane with the criteria, owned paths, verification command, role and tier, and secrets are redacted.
- **AC-9**: The Master-Plan queue shows a `Parallel` column with `safe`, `serial: <reason>` or `n/a`, and `agtoosa next pick` names stories that can run together. A plan without the column still works.
- **AC-10**: A Kiro `tasks.md` that goes through import and export contains the same dependencies as before.
- **AC-11**: `/ag-plan` writes the table when a story has two or more separable parts, and `agtoosa spec approve` fails while `check-parallel` reports an overlap.

## Decisions

- **One engine.** `--dispatch` stays the way Agtoosa starts agents. This story adds the missing checks to `lane merge` with the same functions, so both paths follow one set of rules.
- **Dispatch keeps its rule for failures.** When a dispatched unit fails, units that do not depend on it carry on, as documented in `docs/agent-runs.md`. `lane merge` stops at the first failed wave, as the issue asks.
- **Not in scope:** a hosted or long-running orchestrator, automatic conflict resolution, and removing worktrees without being told to.

## 3. Tasks

- [x] **Task 1**: Do: read the table form next to the bullet form, and add `agtoosa plan check-parallel DEV-n` and `--all` with `--json`. Change only: `agtoosa/workflow/spec_model.py`, `agtoosa/workflow/work_packages.py`, `agtoosa/cli/plan_cmds.py`, `agtoosa/cli/main.py`, `tests/test_parallel_lanes.py`. Leave alone: how dispatch picks units. Test: both forms, an overlap, a graph coupling, a missing graph. Done when: `python -m pytest tests/test_parallel_lanes.py -q` passes. (AC-1, AC-2)
- [x] **Task 2**: Do: gate each lane before it merges, reusing the dispatcher's ownership and architecture checks. Change only: `agtoosa/workflow/lane_gate.py`, `agtoosa/workflow/work_packages.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/cli/delivery_cmds.py`, `tests/test_parallel_lanes.py`. Leave alone: the dispatcher's behaviour; only move shared functions. Test: a clean three-package story, an outside file, a plan edit, a failing test and a failing review. Done when: `python -m pytest tests/test_parallel_lanes.py tests/test_delivery.py -q` passes. (AC-3, AC-4, AC-5, AC-7)
- [x] **Task 3**: Do: write a redacted handoff pack per lane and use one fallback line in both paths. Change only: `agtoosa/workflow/work_packages.py`, `agtoosa/workflow/handoff.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/cli/build_cmd.py`, `tests/test_parallel_lanes.py`. Leave alone: the capsule format. Test: a planted secret and an untracked file never reach a lane; each fallback reason gives the exact line. Done when: `python -m pytest tests/test_parallel_lanes.py -q` passes. (AC-6, AC-8)
- [x] **Task 4**: Do: keep dependencies when importing and exporting Kiro tasks. Change only: `agtoosa/workflow/interchange.py`, `tests/test_parallel_lanes.py`. Leave alone: the other three formats. Test: a round trip with two dependency levels. Done when: `python -m pytest tests/test_parallel_lanes.py tests/test_delivery.py -q` passes. (AC-10)
- [x] **Task 5**: Do: add the `Parallel` column and use it in `next pick`. Change only: `agtoosa/workflow/next_router.py`, `agtoosa/workflow/plan_sync.py`, `agtoosa/workflow/ship_phase.py`, `agtoosa/cli/next_cmd.py`, `docs/Master-Plan.md`, `tests/test_parallel_lanes.py`. Leave alone: the order of the queue. Test: plans with and without the column. Done when: `python -m pytest tests/test_parallel_lanes.py tests/test_next_router.py tests/test_plan_sync.py -q` passes. (AC-9)
- [x] **Task 6**: Do: teach `/ag-plan` and `/ag-build` the table and the lanes, check it on approval, and document it. Change only: `agtoosa/workflow/workflow_skills.py`, `agtoosa/workflow/spec_quality.py`, `docs/delivery.md`, `docs/agent-runs.md`, `tests/test_parallel_lanes.py`. Leave alone: the other skills. Test: approval fails on an overlap and passes with no table. Done when: `python -m pytest tests/test_parallel_lanes.py -q` passes. (AC-11)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| lane result -> main tree | Tampering by the agent that built it | ownership check, test and architecture gate before every merge |
| spec text -> verification command | Tampering: a spec could name a harmful command | only commands from the committed spec run, with the dispatcher's bounded runner and a time limit |
| all boundaries | Spoofing | not applicable: no identities or logins are added |
| all boundaries | Repudiation | every plan, merge, refusal and fallback is written to the lane log |
| all boundaries | Information disclosure | tracked files only, handoff packs redacted via `agtoosa/core/security.py` |
| all boundaries | Denial of service | time limits per check and a cap on parallel runs |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True |

## Observability

- Each lane logs package, wave, status, reason and duration to `.agtoosa/lanes/log.jsonl`, never file content or secrets.

## 4. Dependencies

- DEV-236 (work packages and lanes).
- DEV-281 (agent run orchestration).
- DEV-240 (interchange).
- DEV-225 (`agtoosa next`).

## Amendments

- 2026-12-30: checked against the code. Most of the parallel engine already exists as `build --dispatch`, so the tasks now cover what is missing: the plan check, the lane merge gate, handoff packs, the fallback line, the queue column, Kiro dependencies and the skills. All ten criteria from issue #275 are kept; AC-11 was added for `/ag-plan`.
- 2026-12-30, while building:
  - A lane may not change tests it does not own, although a dispatched run may change all of `tests/`. AC-4 asks for this, and it shows two lanes editing one test at plan time.
  - For lanes, an unresolved link separates two packages only when it may lead from one into the other. DEV-289 made any unresolved link run packages one at a time. With a real graph that includes every standard library call, so no two Python packages would ever share a wave. `build --dispatch` keeps the DEV-289 rule, because this story leaves how it picks units alone.
  - A lane is checked in a scratch worktree on top of the lanes before it, and the main tree only moves to a commit that passed.
  - The fallback applies to stories with two or more packages. Other stories build as before.
  - New plan rows get the column too, in `agtoosa/workflow/spec_authoring.py`.
  - Kiro documents no way to write task dependencies, so export uses a `_Depends: 1, 2_` line like its `_Requirements: 1.1_` line.

## 5. Files

- `agtoosa/workflow/spec_authoring.py`, `tests/test_delivery.py`, `docs/architecture-map.md`

## Approval

- 2026-12-30: approved by Claude (spec bd042426733a), recorded by an agent
