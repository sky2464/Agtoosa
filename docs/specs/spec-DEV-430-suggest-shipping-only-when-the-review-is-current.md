# DEV-430: Suggest shipping only when the review is current

> **Cycle:** DEV-430  
> **Status:** Build-ready  
> **Target version:** 0.1.11  
> **Change:** fix  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- `agtoosa next` reads only the saved verdict (`_review_state` in `agtoosa/workflow/next_router.py`), so an old approved review still leads to shipping. PR 370 lists this as a known limit.
- DEV-426 added `review_state` in `agtoosa/workflow/project_state.py`, which already tells passed, warning, blocked, outdated, unknown and missing apart.
- `project_state` imports `next_router`, so the review functions need a module of their own to avoid an import cycle.

### Asked and answered

- **Q1**: Should a story's tasks be built in one pass, or stay one at a time? — **Answer:** Navid asked for a pick after a review of Agtoosa's purpose. The pick was to keep one task at a time and add one command that finishes a task, with the other suggestions left for later. Navid then asked for the spec (2027-01-02).
- **Q2**: What else belongs in this release? — **Answer:** "write spec for next release including the following suggestions on the end", followed by the 0.1.10 ship report (Navid, 2027-01-02). The report names this gap: "agtoosa next in the terminal can still suggest shipping when the review is out of date."

### Decisions

- **Scope**: `agtoosa next` uses the same review status as Studio before it suggests shipping a story
- **Excluded**: how a review decides its verdict, the readiness checks in `agtoosa ship`, and Studio's screens
- **Constraints**: one shared function decides the status; no import cycle; `next dry` stays read-only and offline
- **Proof**: router tests for each of the six review states, and one for a commit made after the review
- **Risks**: a graph saved by an older version has no commit to compare, so its review reads as unknown and asks for one new review
- **Open**: None.

### Assumptions

- None recorded.

## 1. Goal Contract

- Outcome: agtoosa next suggests shipping only after a passed review of the code as it is now
- Success proof: Router tests show an out-of-date review leads to a review, not to shipping

## 2. Acceptance Criteria

- **AC-1**: For a story with all tasks done, `agtoosa next` suggests shipping only when the shared review status is passed.
- **AC-2**: An outdated or unknown review leads to the review step, and the reason says the code changed after the review or that it cannot be checked.
- **AC-3**: A blocked or warning review that is still current leads to the fix step, as today. A missing review leads to the review step.
- **AC-4**: Studio and `agtoosa next` read the review status from the same function, and the architecture review reports no import cycle.

## 3. Tasks

- [x] **Task 1.1**: Do: move `record_review`, `review_state` and their helpers to a new module, and import them where they are used. Change only: `agtoosa/workflow/review_record.py`, `agtoosa/workflow/project_state.py`, `agtoosa/workflow/studio_data.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/graph/visualizer.py`, `tests/test_studio_api.py`. Leave alone: the saved fields and what each state means. Test: the existing review state tests pass from the new module. Done when: `python -m pytest -q tests/test_studio_api.py tests/test_playbook_sync.py` passes. Criteria: AC-4.
- [x] **Task 1.2**: Do: use the shared status in `decide` in place of the saved verdict. Change only: `agtoosa/workflow/next_router.py`, `tests/test_next_router.py`, `tests/test_work_order.py`, `tests/test_existing_project.py`, `tests/test_verified_workflow_d.py`. Leave alone: how the story is picked, and the version step that runs when nothing is open. Test: all six states, and a commit made after an approved review. Done when: `python -m pytest -q tests/test_next_router.py tests/test_work_order.py tests/test_existing_project.py tests/test_verified_workflow_d.py` passes. Criteria: AC-1, AC-2, AC-3.

## 4. Dependencies

- DEV-426 (shipped in 0.1.10).

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/mcp/tools/review.py`: `suggest_cycle_decoupling`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/release_transaction.py`: `shipping`
  - Called by: `close_version` in `agtoosa/workflow/release_plan.py`, `release` in `agtoosa/workflow/ship_phase.py`
  - Tests: none found
- `agtoosa/workflow/experience.py`: `suggest`
  - Called by: nothing outside this file
  - Tests: `test_experience_and_handoff_helpers` in `tests/test_verified_workflow_c.py`
- `agtoosa/workflow/plan_advice.py`: `suggest`, `next_unblocked`
  - Called by: `prerequisite_step` in `agtoosa/workflow/request_flow.py`
  - Tests: `test_guesses_never_block_and_conflicts_ask` in `tests/test_idea_advice.py`, `test_a_priority_change_keeps_the_old_recommendation_and_adds_no_edge` in `tests/test_idea_advice.py`, `test_advice_risks_and_accept_ignore` in `tests/test_plan.py`
- `agtoosa/workflow/planning.py`: `suggest_estimate`, `next_workday`
  - Called by: `_run` in `agtoosa/cli/plan_cmds.py`, `reconcile` in `agtoosa/workflow/project_manager.py`
  - Tests: `test_estimate_suggestion_names_sources_and_admits_too_few` in `tests/test_plan.py`, `test_planning_dates_and_changes` in `tests/test_verified_workflow_e.py`

## Approval

- 2027-01-02: approved by Navid (spec 4cf1d9b7c9c2), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q -n 4 tests/test_studio_api.py tests/test_playbook_sync.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q -n 4 tests/test_next_router.py tests/test_work_order.py tests/test_existing_project.py tests/test_verified_workflow_d.py` passed (exit 0)
