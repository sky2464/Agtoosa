# DEV-406: Update the public Homebrew tap with each release

> **Cycle:** DEV-406  
> **Status:** Build-ready  
> **Target version:** 0.1.5  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: People who install from the public tap get each new version as soon as it is released
- Success proof: Tests of the tap script against a local tap repository, and the release guide

## 2. Acceptance Criteria

- **AC-1**: The tap script pushes the formula after every download matches its checksum, and does nothing when the tap already has it
- **AC-2**: A checksum mismatch, the wrong version, an older version, a foreign download or a missing checksum leaves the tap unchanged
- **AC-3**: The release guide that ag-ship follows updates the tap after the formula is merged, without asking

## 3. Tasks

- [x] **Task 1.1**: Do: Add the checked tap update and make it the last release step. Change only: `scripts/update_homebrew_tap.py`, `tests/test_update_homebrew_tap.py`, `docs/releasing.md`. Leave alone: the release workflow and the general ag-ship text, which already follows the guide. Test: a local tap is updated once; doubtful formulas are refused. Done when: `python -m pytest -q tests/test_update_homebrew_tap.py` passes. Criteria: AC-1, AC-2, AC-3.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph is out of date for 2 code file(s): scripts/update_homebrew_tap.py, tests/test_update_homebrew_tap.py. Run `agtoosa graph build`.

- `scripts/generate_homebrew_formula.py`: `missing_checksums`, `parse_checksums_from_dir`, `generate_formula`
  - Called by: nothing outside this file
  - Tests: `test_generate_formula_output` in `tests/test_distribution.py`, `test_parse_checksums_from_dir` in `tests/test_distribution.py`
- `agtoosa/workflow/self_update.py`: `download`, `version_numbers`
  - Called by: nothing outside this file
  - Tests: `test_installed_handoff_and_flags` in `tests/test_update_cli.py`
- `agtoosa/cli/release_cmd.py`: `cmd_ship_version`, `onboard_versions`
  - Called by: `dispatch` in `agtoosa/cli/commands/workflow.py`, `cmd_init` in `agtoosa/cli/intake_cmd.py`, `cmd_onboard` in `agtoosa/cli/onboard_cmd.py`
  - Tests: `test_setup_asks_at_a_terminal` in `tests/test_release_plan.py`
- `agtoosa/workflow/release_plan.py`: `_released_members`, `close_version`, `problems`
  - Called by: `onboard_versions` in `agtoosa/cli/release_cmd.py`, `cmd_ship_version` in `agtoosa/cli/release_cmd.py`, `decide` in `agtoosa/workflow/next_router.py` and 2 more
  - Tests: `test_first_tag_with_archived_story_not_merely_planned` in `tests/test_release_consistency.py`, `test_table_and_spec_links_are_checked_without_erasing_history` in `tests/test_release_consistency.py`, `test_the_suggestion_follows_what_the_project_does` in `tests/test_release_plan.py` and 4 more
- `agtoosa/workflow/ship_phase.py`: `release`, `_stage_release`, `ShipError`
  - Called by: `cmd_ship_phase` in `agtoosa/cli/phase_cmds.py`, `go` in `agtoosa/cli/phase_cmds.py`
  - Tests: `test_release_blocks_on_critical_readiness_and_says_why` in `tests/test_phase_workflow.py`, `test_release_rolls_back_after_plan_failure` in `tests/test_phase_workflow.py`, `test_release_updates_changelog_archive_and_plan_in_one_run` in `tests/test_phase_workflow.py` and 5 more

## Approval

- 2027-01-01: approved by Navid (spec aed5a0e1b6e5), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `python -m pytest -q tests/test_update_homebrew_tap.py` passed (exit 0)
