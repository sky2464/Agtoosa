# DEV-405: Publish the version as part of ship

> **Cycle:** DEV-405  
> **Status:** Build-ready  
> **Target version:** 0.1.4  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: One ag-ship run takes a finished version from merged code to a published release
- Success proof: Tests of the shipped ag-ship text and of the ship command's output

## 2. Acceptance Criteria

- **AC-1**: When a story completes its version, ag-ship closes the version in the same pull request, tags the merged commit once its CI is green and confirms the published release, without asking or leaving it to a person
- **AC-2**: ag-ship stops without tagging when the run on the merged commit fails, never moves or reuses a tag, and follows a project rule that keeps publishing for a person

## 3. Tasks

- [x] **Task 1.1**: Do: Make the release part of ag-ship and say so in the command output and guides. Change only: `agtoosa/workflow/workflow_skills.py`, `agtoosa/cli/release_cmd.py`, `tests/test_workflow_skills.py`, `tests/test_release_plan.py`, the installed `ag-ship` copies, `AGENTS.md`, `README.md`, `docs/releasing.md`, `docs/release-planning.md`, `docs/workflow-commands.md`, `docs/simple-flow.md`. Leave alone: the ship command itself, which still never tags, and the public Homebrew tap. Test: the text names each release step and each stop. Done when: `python -m pytest -q tests/test_workflow_skills.py tests/test_release_plan.py` passes. Criteria: AC-1, AC-2.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/cli/release_cmd.py`: `cmd_ship_version`, `onboard_versions`
  - Called by: `dispatch` in `agtoosa/cli/commands/workflow.py`, `cmd_init` in `agtoosa/cli/intake_cmd.py`, `cmd_onboard` in `agtoosa/cli/onboard_cmd.py`
  - Tests: `test_setup_asks_at_a_terminal` in `tests/test_release_plan.py`
- `agtoosa/workflow/workflow_skills.py`: `command_table`, `remove_commands`, `render_command`
  - Called by: `cmd_tracker` in `agtoosa/cli/delivery_cmds.py`, `cmd_skill_install` in `agtoosa/cli/graph_cmd.py`, `cmd_skill_list` in `agtoosa/cli/graph_cmd.py` and 2 more
  - Tests: `test_the_old_names_route_to_ag` in `tests/test_ag_next_skill.py`, `test_ag_status_installs_and_routes` in `tests/test_ag_status_skill.py`, `test_a_refresh_adds_no_copy_in_a_folder_that_had_none` in `tests/test_command_surface.py` and 22 more
- `agtoosa/workflow/release_plan.py`: `close_version`, `finished_version`, `choose_rule`
  - Called by: `onboard_versions` in `agtoosa/cli/release_cmd.py`, `cmd_release` in `agtoosa/cli/release_cmd.py`, `cmd_ship_version` in `agtoosa/cli/release_cmd.py` and 7 more
  - Tests: `test_first_tag_with_archived_story_not_merely_planned` in `tests/test_release_consistency.py`, `test_table_and_spec_links_are_checked_without_erasing_history` in `tests/test_release_consistency.py`, `ruled` in `tests/test_release_plan.py` and 12 more
- `agtoosa/workflow/plan_merge.py`
  - Called by: `cmd_merge_driver` in `agtoosa/cli/release_cmd.py`
  - Tests: `test_new_stories_from_both_sides_are_kept_whole` in `tests/test_plan_json_merge.py`, `test_a_done_status_wins_and_a_removed_story_stays_removed` in `tests/test_plan_json_merge.py`, `test_what_a_person_must_decide_stays_a_conflict` in `tests/test_plan_json_merge.py` and 15 more
- `agtoosa/workflow/ship_phase.py`: `release`, `_stage_release`, `deploy`
  - Called by: nothing outside this file
  - Tests: `test_release_blocks_on_critical_readiness_and_says_why` in `tests/test_phase_workflow.py`, `test_release_rolls_back_after_plan_failure` in `tests/test_phase_workflow.py`, `test_release_updates_changelog_archive_and_plan_in_one_run` in `tests/test_phase_workflow.py` and 6 more

## Approval

- 2026-12-31: approved by Navid (spec 9efa29022581), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_workflow_skills.py tests/test_release_plan.py` passed (exit 0)
