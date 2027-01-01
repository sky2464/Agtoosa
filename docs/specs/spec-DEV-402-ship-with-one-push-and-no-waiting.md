# DEV-402: Ship with one push and no waiting

> **Cycle:** DEV-402  
> **Status:** Build-ready  
> **Target version:** 0.1.3  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Since DEV-399 the commit hook accepts a fix made after the archive commit, so archiving before CI is safe. Waiting for CI first costs a second CI run and two waits.
- Since DEV-400 GitHub merges when the required checks pass, so watching CI changes nothing.

### Asked and answered

- **Q1**: May the full suite move out of the way of shipping? **Answer:** this should be smarter, no need to run that many loop with useless tests

### Assumptions

- **Assumptions accepted by the person:** "no need to run that many loop with useless tests"
- Choosing fewer tests in CI is separate work.

## 1. Goal Contract

- Outcome: ag-ship pushes once, hands the merge to GitHub and ends, without watching CI
- Success proof: The order of the steps in the skill, and this story shipped that way.

## 2. Acceptance Criteria

- **AC-1**: With required checks and auto-merge, the `ag-ship` skill archives the story before the push, pushes once, turns on auto-merge and ends. It says never to watch or poll CI.
- **AC-2**: When a check fails later, the skill says to fix it on the same branch and push again. Without auto-merge or required checks it waits for CI once and merges only when green.

## 3. Tasks

- [x] **Task 1.1**: Do: Put the release before the push and remove the waits. Change only: `agtoosa/workflow/workflow_skills.py`, `docs/how-it-works.md`, `tests/test_workflow_skills.py`. Leave alone: the other skills. Test: the order of the steps and the ban on polling. Done when: `python -m pytest -q tests/test_workflow_skills.py tests/test_docs_truth.py` passes. Criteria: AC-1, AC-2.

## 4. Dependencies

- After DEV-399 and DEV-400.

## Approval

- 2026-12-31: approved by Navid (spec c7a388798474), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_workflow_skills.py tests/test_docs_truth.py` passed (exit 0)
