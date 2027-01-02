# DEV-426: Studio never shows a wrong status

> **Cycle:** DEV-426  
> **Status:** Build-ready  
> **Target version:** 0.1.10  
> **Change:** fix  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- The Graph page treats zero cycles and a score of 80 or more as a passed review, and its status box never reads the verdict (`state.js`, `app.js`).
- A review stores its verdict, time and number of findings, but not the findings, so Studio cannot say why it is blocked.
- Home reads open work from specs; Plan reads `docs/plan/plan.json`. EPIC-002 closed on 2026-12-20, but DEV-064 to DEV-069 are still backlog there.
- Plan shows dates for stories with no estimate because the scheduler assumes one day.
- The token saving is a graph-size ratio from the first 30 symbols, capped at 95%, with 90% shown when it is missing.
- Specs shows the newest five finished stories from `docs/specs` only, so archived stories never appear.
- `agtoosa review` took 14 seconds on this project; the page says 1 second.

### Asked and answered

- **Q1**: Which direction should Studio use: A (dark, left sidebar), B (light, top navigation), or A with a light theme option? **Answer:** "A should be fine for now."
- The person was shown the 20 findings and the three-story order first and said: "good! have this ones and also work with stitch mcp and improve the overal user expireance to get most in simplest and exsiting professional way and look" (2027-01-02).

### Decisions

- **Scope**: findings 1 to 9 of the 2027-01-02 Studio review: review state, open work, dates, token saving, criteria proof, newest specs, review time and index age
- **Excluded**: new look and layout (DEV-427), wording and navigation (DEV-428), how a review decides its verdict, how the grade is scored
- **Constraints**: one shared status decides every screen; unknown is never shown as passed; no new dependencies; stored reasons go through the existing secret redaction and reach the page as text only
- **Proof**: browser-script tests for approved, blocked, warning, out-of-date and missing reviews, and API tests for Home, Plan and Specs
- **Risks**: existing tests expect some of the old claims; they change only where the claim itself is removed
- **Open**:

### Assumptions

- None recorded.

## 1. Goal Contract

- Outcome: Every status, count and date in Studio comes from recorded facts and agrees across all screens
- Success proof: Browser-script and API tests show a blocked, unknown and stale state never reads as passed

## 2. Acceptance Criteria

- **AC-1**: `agtoosa review` stores its verdict, time, commit and up to 20 redacted reasons, in both text and JSON mode; a graph without those fields still opens and shows the review as unknown where a field is needed.
- **AC-2**: One shared status drives Home and every Graph element that mentions a review. Blocked, warning, missing and out-of-date reviews never appear as passed, clean, active or needing no action, and the badge colour and icon match the state.
- **AC-3**: A review is shown as out of date when the commit or the indexed code changed after it.
- **AC-4**: Home and Plan show the same open stories. DEV-064 to DEV-069 are recorded as closed with EPIC-002, and a planned story without a spec is listed on both as needing a spec.
- **AC-5**: Plan shows start and finish dates only for a story that has an estimate and whose open dependencies all have one; other stories show their order and no dates.
- **AC-6**: Studio shows no token-saving percentage and no review duration that was not measured.
- **AC-7**: Story proof is shown as the number of criteria a test cites out of all criteria. Having criteria alone is never called mapped or verified.
- **AC-8**: Specs includes archived stories, newest first, and says how many more there are when the list is shortened.
- **AC-9**: The code index is shown as up to date, out of date or unknown from the recorded file check, never from its existence alone.

## 3. Tasks

- [x] **Task 1.1**: Store why a review was blocked. Do: save commit, time and redacted reasons with each review, and read them back with an out-of-date flag. Change only: `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/workflow/project_state.py`, `tests/test_playbook_sync.py`, `tests/test_studio_api.py`. Leave alone: how the verdict is decided and the review output. Test: python -m pytest -q tests/test_playbook_sync.py tests/test_studio_api.py. Done when: python -m pytest -q tests/test_playbook_sync.py tests/test_studio_api.py passes. Criteria: AC-1, AC-3.
- [x] **Task 1.2**: Use one status everywhere. Do: add one status function and use it for Home, the Graph banner, status box and playbook; remove the token-saving and 1-second claims; show criteria with a test and the real index state. Change only: `agtoosa/graph/web/js/state.js`, `agtoosa/graph/web/js/app.js`, `agtoosa/graph/web/js/home_view.js`, `agtoosa/graph/web/index.html`, `agtoosa/graph/visualizer.py`, `tests/test_studio_scripts.py`, `tests/studio_dom_stub.js`, `tests/test_visualizer.py`, `tests/test_genesis_onboarding.py`, `tests/test_playbook_sync.py`. Leave alone: grade scoring and the metrics module. Test: python -m pytest -q tests/test_studio_scripts.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_playbook_sync.py. Done when: python -m pytest -q tests/test_studio_scripts.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_playbook_sync.py passes. Criteria: AC-2, AC-6, AC-7, AC-9.
- [x] **Task 1.3**: Make Home, Plan and Specs agree. Do: use one list of open work, leave out dates that rest on missing estimates, include archived specs newest first, and close the six EPIC-002 rows. Change only: `agtoosa/workflow/studio_data.py`, `agtoosa/workflow/next_router.py`, `agtoosa/workflow/plan_sync.py`, `agtoosa/graph/web/js/plan_view.js`, `agtoosa/graph/web/js/specs_view.js`, `docs/Master-Plan.md`, `docs/plan/plan.json`, `tests/test_studio_api.py`, `tests/test_next_router.py`. Leave alone: the scheduler's own one-day default used by the command line. Test: python -m pytest -q tests/test_studio_api.py tests/test_next_router.py. Done when: python -m pytest -q tests/test_studio_api.py tests/test_next_router.py passes. Criteria: AC-4, AC-5, AC-8.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/graph/web/js/home_view.js`: `showStudioScreen`
  - Called by: `switchView` in `agtoosa/graph/web/js/app.js`
  - Tests: none found
- `agtoosa/workflow/studio_data.py`: `StudioActionError`, `StudioData`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`
  - Tests: `test_studio_lists_old_plan_stories` in `tests/test_existing_project.py`, `test_a_migrated_project_is_not_told_to_migrate_again` in `tests/test_existing_project.py`, `test_studio_starts_a_ready_unsigned_story_only` in `tests/test_optional_signature.py` and 4 more
- `agtoosa/cli/help_cmd.py`: `cmd_first_screen`, `print_status_notes`
  - Called by: `dispatch` in `agtoosa/cli/commands/project.py`, `main` in `agtoosa/cli/main.py`
  - Tests: none found
- `agtoosa/refactor/prune.py`: `split_wrong`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/project_layout.py`: `wrong_case`
  - Called by: `plan` in `agtoosa/workflow/case_repair.py`, `check_docs_case` in `agtoosa/workflow/doctor.py`, `readiness` in `agtoosa/workflow/intake.py`
  - Tests: `test_a_docs_folder_tracked_in_another_case_is_reported` in `tests/test_existing_project_results.py`

## Approval

- 2027-01-02: approved by Navid (spec cda5f16a3cd6), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_playbook_sync.py tests/test_studio_api.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q tests/test_studio_scripts.py tests/test_visualizer.py tests/test_genesis_onboarding.py tests/test_playbook_sync.py tests/test_playbooks.py` passed (exit 0)
- 2027-01-02 Task 1.3: `python -m pytest -q tests/test_studio_api.py tests/test_next_router.py` passed (exit 0)
