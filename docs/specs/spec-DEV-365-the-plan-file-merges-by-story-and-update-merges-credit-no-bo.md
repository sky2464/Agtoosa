# DEV-365: The plan file merges by story and update merges credit no bot

> **Cycle:** DEV-365  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: Parallel stories merge docs/plan/plan.json without a conflict, and main updates of a pull request add no bot co-author.
- Success proof: python -m pytest tests/test_plan_json_merge.py -q passes

## 2. Acceptance Criteria

- **AC-1**: `agtoosa merge-driver` merges `docs/plan/plan.json` by key: stories added or changed on either side are kept, a done status wins, and the result is valid JSON in the usual format.
- **AC-2**: A value changed differently on both sides, a deleted story that the other side changed, or a file that is not valid JSON or repeats a key stays a conflict.
- **AC-3**: The pull request update workflow authors its merge commit as the author of the branch's last own commit, not as a bot, and skips a branch where no such author is found.

## 3. Tasks

- [x] **Task 1.1**: Do: merge the plan file as JSON. Change only: `agtoosa/workflow/plan_merge.py`, `agtoosa/cli/release_cmd.py`, `agtoosa/cli/main.py`, `.gitattributes`, `docs/merge-driver.md`, `docs/power-users.md`, `CLAUDE.md`, `tests/test_plan_json_merge.py`. Leave alone: the changelog and Master-Plan merge. Test: parallel stories, real conflicts, damaged files, a real git merge. Done when: `python -m pytest tests/test_plan_json_merge.py tests/test_plan_merge.py -q` passes. (AC-1, AC-2)
- [x] **Task 1.2**: Do: author update merges as the branch author. Change only: `.github/workflows/agtoosa-pr-heal.yml`, `docs/merge-driver.md`, `tests/test_plan_json_merge.py`. Leave alone: which branches are updated. Test: run the workflow script against a local repository. Done when: `python -m pytest tests/test_plan_json_merge.py tests/test_plan_merge.py -q` passes. (AC-3)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/plan_merge.py`: `run_driver`, `resolve_hunk`, `install`
  - Called by: `cmd_merge_driver` in `agtoosa/cli/release_cmd.py`
  - Tests: none found
- `agtoosa/cli/release_cmd.py`: `cmd_merge_driver`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: none found
- `agtoosa/cli/main.py`: `cmd_update`, `main`
  - Called by: nothing outside this file
  - Tests: `capture_args` in `tests/cli_capture.py`, `make_workspace` in `tests/cli_capture.py`, `test_cli_agent_init_command` in `tests/test_agent_rules.py` and 248 more
- `agtoosa/workflow/repo_upkeep.py`: `branches_plan`, `branches_run`, `labels_plan`
  - Called by: `_repo_upkeep` in `agtoosa/cli/ops_cmds.py`
  - Tests: `test_only_old_merged_unprotected_branches_are_deleted` in `tests/test_maintainer_cmds.py`, `test_the_default_branch_stays_even_when_unprotected` in `tests/test_maintainer_cmds.py`, `test_a_branch_that_changes_while_running_is_kept` in `tests/test_maintainer_cmds.py`
- `agtoosa/workflow/plan_sync.py`: `refresh_parallel`, `parse_master_plan`, `normalize_status`
  - Called by: `_run` in `agtoosa/cli/plan_cmds.py`, `_status` in `agtoosa/workflow/issue_sync.py`, `plan_stories` in `agtoosa/workflow/issue_sync.py` and 3 more
  - Tests: `test_the_queue_column_is_filled_and_read` in `tests/test_parallel_lanes.py`, `test_a_plan_without_the_column_is_left_alone` in `tests/test_parallel_lanes.py`, `test_sync_creates_plan_from_specs_and_master_plan` in `tests/test_plan_sync.py` and 11 more

## Approval

- 2026-12-31: approved by Navid (spec b63195efc577), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_plan_json_merge.py tests/test_plan_merge.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_plan_json_merge.py tests/test_plan_merge.py -q` passed (exit 0)
