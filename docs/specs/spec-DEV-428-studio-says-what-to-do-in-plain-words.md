# DEV-428: Studio says what to do in plain words

> **Cycle:** DEV-428  
> **Status:** Build-ready  
> **Target version:** 0.1.10  
> **Change:** feature  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- The server already sends the next slash command to Home, but the page only shows terminal commands, so an idle project shows none.
- The grade's reasons are calculated and sent to the page as warnings without their point cost.
- Specs prints Markdown backticks as typed and has no filter.
- Agents shows up to five separate messages that all mean nothing is running.
- Advanced is both a Graph menu and a page mode.

### Asked and answered

- **Q1**: Which direction should Studio use: A (dark, left sidebar), B (light, top navigation), or A with a light theme option? **Answer:** "A should be fine for now."
- The person was shown the 20 findings and the three-story order first and said: "good! have this ones and also work with stitch mcp and improve the overal user expireance to get most in simplest and exsiting professional way and look" (2027-01-02).

### Decisions

- **Scope**: findings 14 to 20: next actions, forecast help, grade reasons, unmatched references, a searchable Specs page, plain words and single empty states
- **Excluded**: running a review from the page, editing specs or estimates in the page, translations, changes to command-line wording
- **Constraints**: commands are copied, never run; project text is added as text, never as markup; existing Approve and Run rules stay the same
- **Proof**: browser-script tests for each state plus a walk through all five sections in a browser
- **Risks**: removing the Simple and Advanced modes could hide a view, so every view must stay reachable from the Graph tabs
- **Open**:

### Assumptions

- None recorded.

## 1. Goal Contract

- Outcome: Every Studio screen explains its state in plain words and offers the next useful action
- Success proof: Browser-script tests cover next actions, grade reasons, spec search and single empty states

## 2. Acceptance Criteria

- **AC-1**: Home shows one next action with a command to copy, including the slash command when no story is open.
- **AC-2**: A blocked review shows its reasons on Home and Graph, with the affected file and the command that helps; when no reason was stored it says to run the review again.
- **AC-3**: When there is no forecast, Plan says how many estimates are missing and gives the command to add one; Home does not repeat the message.
- **AC-4**: The Graph overview lists each reason the grade was lowered and its points, and the points add up to the difference from 100.
- **AC-5**: References not matched to project code are split into outside libraries and names that could not be found, or shown as not known when they cannot be split, and are not presented as an error by themselves.
- **AC-6**: Specs can be filtered by ID, title and open or done; choosing a story shows its full criteria and proof beside the list, and code names appear as code without backticks.
- **AC-7**: The words DAG, Spaghetti-Proof, Autopilot, dispatch and centrality do not appear in Studio's own text, and there is one set of Graph tabs with no Simple or Advanced mode.
- **AC-8**: With no runs, Agents shows one empty message with the next action; with runs, each fact appears once.

## 3. Tasks

- [x] **Task 1.1**: Give Home and Graph useful answers. Do: show the next action, review reasons, grade reasons with points, and the split of unmatched references. Change only: `agtoosa/graph/metrics.py`, `agtoosa/graph/trust_report.py`, `agtoosa/graph/visualizer.py`, `agtoosa/graph/web/js/home_view.js`, `agtoosa/graph/web/js/state.js`, `agtoosa/graph/web/js/app.js`, `agtoosa/graph/web/index.html`, `tests/test_metrics.py`, `tests/test_studio_scripts.py`, `tests/test_studio_api.py`. Leave alone: the grade's total and limits. Test: python -m pytest -q tests/test_metrics.py tests/test_studio_scripts.py tests/test_studio_api.py. Done when: python -m pytest -q tests/test_metrics.py tests/test_studio_scripts.py tests/test_studio_api.py passes. Criteria: AC-1, AC-2, AC-4, AC-5.
- [x] **Task 1.2**: Make Specs easy to search. Do: add the filter, the list with details beside it, and code formatting built from text nodes. Change only: `agtoosa/workflow/studio_data.py`, `agtoosa/graph/web/js/specs_view.js`, `agtoosa/graph/web/css/views.css`, `agtoosa/graph/web/index.html`, `tests/test_studio_api.py`, `tests/test_studio_scripts.py`. Leave alone: Approve and its session check. Test: python -m pytest -q tests/test_studio_api.py tests/test_studio_scripts.py. Done when: python -m pytest -q tests/test_studio_api.py tests/test_studio_scripts.py passes. Criteria: AC-6.
- [x] **Task 1.3**: Use plain words and one empty state. Do: rewrite Studio's own text, merge the Graph tabs, and simplify the Plan and Agents empty states. Change only: `agtoosa/graph/web/index.html`, `agtoosa/graph/web/js/app.js`, `agtoosa/graph/web/js/state.js`, `agtoosa/graph/web/js/network_view.js`, `agtoosa/graph/web/js/radar_view.js`, `agtoosa/graph/web/js/playbooks.js`, `agtoosa/graph/web/js/plan_view.js`, `agtoosa/graph/web/js/agents_view.js`, `agtoosa/graph/web/js/runs_view.js`, `agtoosa/graph/web/css/views.css`, `agtoosa/graph/visualizer.py`, `tests/test_studio_scripts.py`, `tests/test_studio_api.py`, `tests/test_studio_runs.py`, `tests/test_visualizer.py`, `tests/test_genesis_onboarding.py`. Leave alone: command-line text and the playbooks' file paths. Test: python -m pytest -q tests/test_studio_scripts.py tests/test_studio_api.py tests/test_studio_runs.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_playbooks.py. Done when: python -m pytest -q tests/test_studio_scripts.py tests/test_studio_api.py tests/test_studio_runs.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_playbooks.py passes. Criteria: AC-3, AC-7, AC-8.

## 4. Dependencies

- DEV-427

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/graph/web/js/home_view.js`: `showStudioScreen`, `studioAction`
  - Called by: `renderAgents` in `agtoosa/graph/web/js/agents_view.js`, `switchView` in `agtoosa/graph/web/js/app.js`, `renderSpecs` in `agtoosa/graph/web/js/specs_view.js`
  - Tests: none found
- `agtoosa/workflow/studio_data.py`: `StudioActionError`, `StudioData`, `home`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`
  - Tests: `test_studio_lists_old_plan_stories` in `tests/test_existing_project.py`, `test_a_migrated_project_is_not_told_to_migrate_again` in `tests/test_existing_project.py`, `test_studio_starts_a_ready_unsigned_story_only` in `tests/test_optional_signature.py` and 4 more
- `agtoosa/graph/web/js/runs_view.js`: `offerRunsTab`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/cli/help_cmd.py`: `cmd_first_screen`, `print_next_notes`
  - Called by: `main` in `agtoosa/cli/main.py`, `cmd_next` in `agtoosa/cli/next_cmd.py`
  - Tests: none found
- `agtoosa/workflow/next_router.py`: `_review_state`, `_select_story`
  - Called by: nothing outside this file
  - Tests: `test_next_router_story_and_decision_models` in `tests/test_verified_workflow_d.py`

## Approval

- 2027-01-02: approved by Navid (spec c11320f4eb77), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_metrics.py tests/test_studio_scripts.py tests/test_studio_api.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q tests/test_studio_api.py tests/test_studio_scripts.py` passed (exit 0)
- 2027-01-02 Task 1.3: `python -m pytest -q tests/test_studio_scripts.py tests/test_studio_api.py tests/test_studio_runs.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_playbooks.py` passed (exit 0)
