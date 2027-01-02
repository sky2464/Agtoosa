# DEV-422: Build records proof so ship starts ready

> **Cycle:** DEV-422  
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

- **Assumptions accepted by the person:** "Approve DEV-403 through DEV-422 and move them to next release" (Navid, 2027-01-01), after reviewing the root-cause brainstorm for slow ag-ship.

## 1. Goal Contract

- Outcome: Build records acceptance-criteria test results as it goes and ship runs only scoped tests locally
- Success proof: test shows ship readiness passes right after build without rerunning proof

## 2. Acceptance Criteria

- **AC-1**: Build records passing results against each acceptance criterion
- **AC-2**: Ship readiness passes without extra proof runs after a build
- **AC-3**: Ship runs only agtoosa test scope locally, not the full related suite

## 3. Tasks

- [x] **Task 1.1**: Record proof in build loop Change only: `agtoosa/core/evidence.py`, `agtoosa/workflow/build_loop.py`, `agtoosa/cli/build_cmd.py`, `tests/test_build_loop.py`. Criteria: AC-1, AC-2.
- [x] **Task 1.2**: Limit ship local tests to scope Change only: `agtoosa/workflow/workflow_skills.py`, `tests/test_build_loop.py` and the installed ag-ship copies. Criteria: AC-3.

## 4. Dependencies

- None recorded.

## Approval

- 2027-01-01: approved by Navid (spec 3db0c5024fa2), recorded by an agent
- 2027-01-02: approved by Navid (spec 784c4779c7d1), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_build_loop.py -k proof` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q tests/test_build_loop.py tests/test_workflow_skills.py` passed (exit 0)

## Amendments

- 2027-01-02: Name the files each task changed and the criteria it proves (after approval; needs re-approval)
