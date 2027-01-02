# DEV-429: Finish a task with one command

> **Cycle:** DEV-429  
> **Status:** Build-ready  
> **Target version:** 0.1.11  
> **Change:** feature  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- `/ag-build` asks the assistant to run `graph build`, `review --strict`, `git add` and `build --done` separately for every task.
- `agtoosa build --done` runs the test but not the architecture review, so a skipped review still ticks the task (`complete_task` in `agtoosa/workflow/build_loop.py`).
- On this project a graph refresh took 4 seconds and a strict review 15 seconds. A nine-task run took 34 minutes, and its recorded task times add up to about 2.5 minutes.
- Dispatched and lane work also calls `complete_task` and has its own architecture gate, so the review must not run twice there.

### Asked and answered

- **Q1**: Should a story's tasks be built in one pass, or stay one at a time? — **Answer:** Navid asked for a pick after a review of Agtoosa's purpose. The pick was to keep one task at a time and add one command that finishes a task, with the other suggestions left for later. Navid then asked for the spec (2027-01-02).
- **Q2**: What else belongs in this release? — **Answer:** "write spec for next release including the following suggestions on the end", followed by the 0.1.10 ship report (Navid, 2027-01-02). Its suggestions are covered by DEV-430 and DEV-431.

### Decisions

- **Scope**: `agtoosa build DEV-n --done --test "<command>"` refreshes the graph, runs the strict review and the test, stages the task's files, then ticks and commits. `/ag-build` uses that one command
- **Excluded**: building several tasks in one pass, changes to how tests are chosen, a shorter path for small fixes, and recording where a run's time goes
- **Constraints**: one task per commit stays; no new dependency; `complete_task` keeps its behaviour for dispatched and lane work; unrelated changed files are never committed
- **Proof**: tests for a blocked review, a strict warning, a failing test, unrelated files and a clean finish
- **Risks**: staging the wrong files, so only files already staged or named by the task are included and the rest are listed; `build --done` takes about 20 seconds longer on this project when it is run alone
- **Open**: None.

### Assumptions

- The command stages a changed file only when the task names it. This is the cautious choice and was not asked as a question.

## 1. Goal Contract

- Outcome: One command refreshes the graph, runs the strict architecture review and the task's test, then ticks and commits the task, stopping at the first failure
- Success proof: Build loop tests show a failed review or test leaves nothing ticked or committed

## 2. Acceptance Criteria

- **AC-1**: `agtoosa build DEV-n --done --test "<command>"` refreshes the graph, runs the strict architecture review, then runs the test, in that order, and stops at the first failure.
- **AC-2**: After a failed refresh, review or test, no task is ticked, nothing is committed, and the spec, the plan and the staged files are as they were. The message names the failed step and its reason.
- **AC-3**: Changed files the task names in backticks are staged with the files already staged. Other changed files are listed and left out of the commit.
- **AC-4**: After a clean finish, `agtoosa next` shows the saved review as current for the commit the command made, when no indexed file other than the spec and the plan changed after the review.
- **AC-5**: Dispatched and lane work does not run a second review.
- **AC-6**: `/ag-build` tells the assistant to run this one command per task, and no longer lists the graph build, the review and staging as separate steps before it.

## 3. Tasks

- [x] **Task 1.1**: Do: add `finish_task`, which refreshes the graph, runs the strict review, runs the test, stages the named files and then completes the task; restore the staged files on failure and save the review again for the new commit. Change only: `agtoosa/workflow/build_loop.py`, `tests/test_build_loop.py`. Leave alone: `complete_task` as dispatch and lanes use it, and how a review decides its verdict. Test: a blocked review, a strict warning, a failing test, an unrelated changed file, a file staged beforehand, and a clean finish. Done when: `python -m pytest -q tests/test_build_loop.py tests/test_dispatch_recovery.py` passes. Criteria: AC-1, AC-2, AC-3, AC-4, AC-5.
- [x] **Task 1.2**: Do: call `finish_task` from `agtoosa build --done`, show one short result with any files left out, and give the same facts in `--json`. Change only: `agtoosa/cli/build_cmd.py`, `agtoosa/cli/commands/project.py`, `tests/test_cli_contracts.py`. Leave alone: `--dispatch` and `--expedite`. Test: the text and JSON results for a pass and for a blocked review. Done when: `python -m pytest -q tests/test_cli_contracts.py tests/test_build_loop.py` passes. Criteria: AC-1, AC-2, AC-3.
- [x] **Task 1.3**: Do: shorten the `/ag-build` steps to the one command and refresh its installed copies. Change only: `agtoosa/workflow/workflow_skills.py`, `docs/how-it-works.md`, `tests/test_workflow_skills.py`, `.agents/skills/ag-build/SKILL.md`, `.claude/skills/ag-build/SKILL.md`, `.cursor/commands/ag-build.md`, `.gemini/commands/ag-build.toml`, `.github/prompts/ag-build.prompt.md`, `.opencode/commands/ag-build.md`, `.opencode/skills/ag-build/SKILL.md`, `.windsurf/workflows/ag-build.md`. Leave alone: the lane steps, checkpoints and the rule to build one task only. Test: the skill names the command once and no longer lists the separate steps. Done when: `python -m pytest -q tests/test_workflow_skills.py` passes. Criteria: AC-6.

## 4. Dependencies

- DEV-430 (the shared review status).

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/build_loop.py`: `tick_task`, `complete_task`
  - Called by: `cmd_build_story` in `agtoosa/cli/build_cmd.py`, `_integrate` in `agtoosa/workflow/dispatch.py`
  - Tests: `test_hand_written_approval_is_rejected` in `tests/test_approvals.py`, `test_status_edit_alone_does_not_unlock_build_when_signatures_are_required` in `tests/test_approvals.py`, `test_each_completed_task_gets_a_commit_and_a_recorded_result` in `tests/test_build_loop.py` and 12 more
- `agtoosa/workflow/lane_gate.py`: `architecture_gate`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/run_queue.py`: `finish`
  - Called by: nothing outside this file
  - Tests: `test_queue_recover_once_and_fence_old_finish` in `tests/test_ops.py`, `test_invalid_reset_uses_positive_default` in `tests/test_queue_backoff.py`, `test_parallel_limits_keep_longest_pause` in `tests/test_queue_backoff.py` and 2 more
- `agtoosa/workflow/revert.py`: `_commits`
  - Called by: nothing outside this file
  - Tests: `test_revert_commit_listing_and_reopen` in `tests/test_verified_workflow_f.py`
- `agtoosa/cli/proof_cmds.py`: `_finish`
  - Called by: nothing outside this file
  - Tests: none found

## Approval

- 2027-01-02: approved by Navid (spec 97f781b9e568), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q -n 4 tests/test_build_loop.py tests/test_dispatch_recovery.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q -n 4 tests/test_cli_contracts.py tests/test_build_loop.py` passed (exit 0)
- 2027-01-02 Task 1.3: `python -m pytest -q -n 4 tests/test_workflow_skills.py tests/test_slash_commands.py` passed (exit 0)
