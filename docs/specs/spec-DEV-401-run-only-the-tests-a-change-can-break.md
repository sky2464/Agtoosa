# DEV-401: Run only the tests a change can break

> **Cycle:** DEV-401  
> **Status:** Build-ready  
> **Target version:** 0.1.3  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Every pull request with a code change ran about 3,200 tests up to seven times. Three minutes of that were Windows.
- Choosing test files by name picked 64 to 248 of 265 files. Following callers in the project graph picks single tests.
- Seven failures of earlier pull requests were replayed: the graph, with the links listed in AC-1, chose the failing tests each time.

### Asked and answered

- **Q1**: May the full suite run after the merge instead of before it? **Answer:** this should be smarter, no need to run that many loop with useless tests
- **Q2**: Build it as DEV-401, with recorded data? **Answer:** yes; then: use agtoosa graph and also only run tests if absulutly needed

### Assumptions

- **Assumptions accepted by the person:** "use agtoosa graph and also only run tests if absulutly needed"
- A link the graph misses can let a failure reach `main`. The full run after the merge finds it, and a release needs that run to be green.

## 1. Goal Contract

- Outcome: A pull request and a local check run only the tests the project graph links to the change
- Success proof: Replayed past failures are still caught, and a later pull request runs only linked tests on GitHub.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa test scope` names single tests linked to the change: callers of a changed function, tests that run a changed command, users of a changed constant, tests that read a changed file, and tests that scan the repository when code changed. `--json` gives the reason for each.
- **AC-2**: Comments and files no test reads need no test. Without a graph, or when it has no answer, whole files are chosen by name as before, with the reason.
- **AC-3**: A pull request runs only those tests, once, on Linux. Windows and the grammars run only when platform code or the parser changed. A change to the test setup, or any error, runs everything.
- **AC-4**: After a merge that changed code, `main` runs the full suite. While the last run on `main` is red, a pull request runs everything.

## 3. Tasks

- [x] **Task 1.1**: Do: Choose tests from the graph and use it in `agtoosa test scope`. Change only: `agtoosa/workflow/related_tests.py`, `agtoosa/workflow/testing_scope.py`, `agtoosa/cli/hygiene_cmds.py`, `docs/framework-safety.md`, `tests/test_related_tests.py`. Leave alone: the choice by name. Test: each link, no link, and no answer. Done when: `python -m pytest -q tests/test_related_tests.py tests/test_branch_test_scope.py` passes. Criteria: AC-1, AC-2.
- [x] **Task 2.1**: Do: Use the choice in CI. Change only: `scripts/ci_scope.py`, `.github/workflows/pytest.yml`, `docs/merge-driver.md`, `AGENTS.md`, `tests/test_ci_scope.py`. Leave alone: the names of the required checks. Test: each kind of change, a red `main`, and errors. Done when: `python -m pytest -q tests/test_ci_scope.py` passes. Criteria: AC-3, AC-4.

## 4. Dependencies

- After DEV-400.

## Approval

- 2026-12-31: approved by Navid (spec 663570982e10), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_related_tests.py tests/test_branch_test_scope.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_ci_scope.py` passed (exit 0)
