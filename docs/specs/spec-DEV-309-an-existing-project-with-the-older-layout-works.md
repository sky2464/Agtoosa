# DEV-309: An existing project with the older layout works after onboarding

> **Cycle:** DEV-309  
> **Status:** Build-ready  
> **Type:** story

---

## 1. Goal Contract

- Outcome: Running Agtoosa on a project that used the older AgToosa layout shows its open work, replaces the old rules safely, and gives query, impact, audit and Studio answers that are correct for that project
- Success proof: `tests/test_existing_project.py` passes, along with the full test suite

## 2. Acceptance Criteria

- **AC-1**: `agtoosa next` and Studio show open stories that only an older Master-Plan lists, read a finished status behind any leading mark, and name `agtoosa migrate legacy` only while the older layout is still there
- **AC-2**: When several symbols share a name, `graph impact` uses the most used one and lists the others with their exact ids
- **AC-3**: `query` keeps part of the budget for the best matches, and the pack stays within the budget
- **AC-4**: `audit` flags only code symbols with far more dependencies than their peers, not docs, tests or whole files
- **AC-5**: Onboarding replaces the managed rules block of a v0.x install, keeps all text outside its markers, and the change can be undone
- **AC-6**: The internal `/agi-*` skills are installed only in the Agtoosa repository, and a skill the user wrote is never removed
- **AC-7**: `migrate legacy` leaves the skills that the current version installs in place
- **AC-8**: Studio shows the installed version and the last review verdict, with no fixed readiness claim

## 3. Tasks

- [x] **Task 1.1**: Read the older plan in `agtoosa/workflow/old_plan.py` and use it in `agtoosa/workflow/next_router.py` and `agtoosa/workflow/studio_data.py` (AC-1)
- [x] **Task 1.2**: Choose the most used match in `agtoosa/graph/query.py` and print the others in `agtoosa/cli/graph_cmd.py` (AC-2)
- [x] **Task 1.3**: Keep the best matches in `agtoosa/core/context_selection.py` and `agtoosa/core/submodular.py` (AC-3)
- [x] **Task 1.4**: Compare code symbols with their peers in `agtoosa/review/socratic_audit.py` (AC-4)
- [x] **Task 1.5**: Replace the old rules block in `agtoosa/core/agent_rules.py` and report it from `agtoosa/workflow/onboard.py` and `agtoosa/cli/onboard_cmd.py` (AC-1, AC-5)
- [x] **Task 1.6**: Limit the internal skills in `agtoosa/workflow/workflow_skills.py` (AC-6)
- [x] **Task 1.7**: Skip current skills in `agtoosa/workflow/legacy_migrate.py` (AC-7)
- [x] **Task 1.8**: Show the real version and verdict in `agtoosa/graph/visualizer.py`, `agtoosa/graph/web/index.html` and `agtoosa/graph/web/js/state.js` (AC-8)

## 4. Dependencies

- None recorded.

## Evidence

- 2026-12-24: `tests/test_existing_project.py` covers AC-1 to AC-8

## Approval

- 2026-12-24: approved by Navid (spec edc713392909)
