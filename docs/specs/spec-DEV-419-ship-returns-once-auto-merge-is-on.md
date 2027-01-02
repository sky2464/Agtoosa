# DEV-419: Ship returns once auto-merge is on

> **Cycle:** DEV-419  
> **Status:** Build-ready  
> **Target version:** 0.1.9  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Nothing recorded yet.

### Asked and answered

- Nothing recorded yet.

### Assumptions

- **Assumptions accepted by the person:** "Approve DEV-419 through DEV-406 and move them to next release" (Navid, 2027-01-01), after reviewing the root-cause brainstorm for slow ag-ship.

## 1. Goal Contract

- Outcome: ag-ship finishes when the PR has auto-merge enabled, without watching CI
- Success proof: test of ship flow shows no checks watch

## 2. Acceptance Criteria

- **AC-1**: Ship ends after auto-merge is enabled and reports the PR link
- **AC-2**: Ship never runs gh pr checks --watch

## 3. Tasks

- [x] **Task 1.1**: Remove the CI wait from the ship steps Change only: `agtoosa/workflow/workflow_skills.py`, `tests/test_workflow_skills.py` and the installed ag-ship copies. Criteria: AC-1, AC-2.

## 4. Dependencies

- None recorded.

## Approval

- 2027-01-01: approved by Navid (spec 6190d39a6d45), recorded by an agent
- 2027-01-02: approved by Navid (spec 67e7b652028b), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_workflow_skills.py` passed (exit 0)

## Amendments

- 2027-01-02: Name the files each task changed and the criteria it proves (after approval; needs re-approval)
