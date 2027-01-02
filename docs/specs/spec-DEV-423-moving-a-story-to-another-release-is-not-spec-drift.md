# DEV-423: Moving a story to another release is not spec drift

> **Cycle:** DEV-423  
> **Status:** Build-ready  
> **Target version:** 0.1.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- The drift check treats any edit to an approved spec as needing a citing test. `agtoosa release plan` rewrites the target version line of unbuilt specs, so moving a story blocks the pull request. The override record lives under `.agtoosa/`, which CI does not see.

### Asked and answered

- **Q1**: The gate blocks the 0.1.8 release because four unbuilt specs moved to 0.1.9; should the check ignore version-line-only edits, as DEV-423 in 0.1.8? **Answer:** Go with the recommended fix: add DEV-423 and release 0.1.8

### Decisions

- **Scope**: version-line-only edits to a spec are not drift
- **Excluded**: overrides, ownership checks and any other gate
- **Constraints**: any other change to an approved spec still needs proof
- **Proof**: a test with a real Git base revision
- **Risks**: loosening the gate more than intended, so only that one line is ignored
- **Open**:

### Assumptions

- None recorded.

## 1. Goal Contract

- Outcome: Replanning an unbuilt story into another release passes the architecture gate
- Success proof: A test shows a version-line-only edit is not drift and any other spec edit still is

## 2. Acceptance Criteria

- **AC-1**: A change to only a spec's Target version line does not require a test citing its criteria; any other edit to an approved spec still does

## 3. Tasks

- [x] **Task 1.1**: Do: skip version-line-only spec edits in the drift check. Change only: `agtoosa/workflow/spec_drift.py`, `tests/test_spec_drift.py`. Leave alone: ownership, lost-proof and failing-proof checks. Test: python -m pytest -q tests/test_spec_drift.py. Done when: python -m pytest -q tests/test_spec_drift.py passes.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph is out of date for 2 code file(s): agtoosa/workflow/spec_drift.py, tests/test_spec_drift.py. Run `agtoosa graph build`.

- `agtoosa/workflow/spec_drift.py`: `proof_pairs`, `retargeted_specs`, `failing_test_files`
  - Called by: `cmd_lifecycle_review` in `agtoosa/cli/lifecycle_cmd.py`, `_drift` in `agtoosa/cli/spec_cmd.py`, `_spec_links` in `agtoosa/graph/project_graph.py` and 3 more
  - Tests: `test_owned_change_with_proof_passes` in `tests/test_spec_drift.py`, `test_proof_pairing_rules` in `tests/test_spec_drift.py`, `test_ac4_override_needs_a_recorded_decision_and_expires` in `tests/test_spec_drift.py` and 9 more
- `agtoosa/review/intelligence.py`: `check_spec_drift`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/criteria_conversion.py`: `_line`, `edits`, `_lines`
  - Called by: `_build` in `agtoosa/workflow/legacy_migrate.py`
  - Tests: `test_edits_cover_markdown_and_tests_and_list_source` in `tests/test_criteria_conversion.py`, `test_only_tracked_files_are_read` in `tests/test_criteria_conversion.py`
- `agtoosa/core/lifecycle.py`: `verify_ship_proof`
  - Called by: `cmd_lifecycle_ship` in `agtoosa/cli/lifecycle_cmd.py`, `verify_ship` in `agtoosa/mcp/tools/workflow.py`
  - Tests: `test_story_without_tasks_cannot_ship` in `tests/test_ag2sa_regressions.py`, `test_done_status_without_task_list_can_ship` in `tests/test_ag2sa_regressions.py`, `test_planned_status_without_task_list_cannot_ship` in `tests/test_ag2sa_regressions.py` and 6 more
- `agtoosa/workflow/other_copies.py`: `_script_python`, `_reported_version`, `find_other_copies`
  - Called by: `cmd_version` in `agtoosa/cli/main.py`
  - Tests: `_find` in `tests/test_other_copies.py`, `test_broken_pipx_install_is_reported_once_and_kept` in `tests/test_other_copies.py`, `test_windows_wrapper_of_the_running_venv_is_not_another_copy` in `tests/test_other_copies.py`

## Approval

- 2027-01-01: approved by Navid (spec b9ba5e2718f7), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_spec_drift.py` passed (exit 0)
