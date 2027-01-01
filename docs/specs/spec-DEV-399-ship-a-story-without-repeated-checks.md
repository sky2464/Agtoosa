# DEV-399: Ship a story without repeated checks

> **Cycle:** DEV-399  
> **Status:** Build-ready  
> **Target version:** 0.1.3  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- On 2026-12-31 a ship took about 9 minutes from the release commit to the pull request. The skill does not ask for a full test run; the agent added one. CI then failed on a file-name case difference a Mac cannot show.
- `agtoosa ci review --base-ref origin/main` took 2m46s. 93% of the profiled time was `compute_impact`, which loads the whole graph and computes a spectral radius once per changed symbol. Neither the review nor the pull request bot reads that result.
- The story was archived before CI ran, so the commit hook refused the follow-up fix: an archived spec counted only for uncommitted moves.
- `agtoosa test scope` picks related tests, but reads uncommitted files only.

### Asked and answered

- **Q1**: Which of the six proposed changes should be built? **Answer:** do them all

### Assumptions

- **Assumptions accepted by the person:** "do them all", in reply to the written proposal
- CI stays the place where the full suite runs. A local run covers related tests only.
- A failed run is never remembered as a pass, and any code, test or configuration change runs the tests again.
- Stories that ship without a pull request keep working with `agtoosa ship --release` as before.

## 1. Goal Contract

- Outcome: ag-ship reaches an open pull request in about a minute, runs no test twice, and archives a story only after CI is green
- Success proof: Timings of `agtoosa ci review` before and after on the same branch with the same verdict, plus tests for the scope, the remembered pass, the hook rule and the skill order.

## 2. Acceptance Criteria

- **AC-1**: A branch review and the pull request bot compute dependents without the spectral part. Counts, dependents, order and verdict are the same as before, and `agtoosa graph impact` still reports shockwave intensity.
- **AC-2**: `agtoosa test scope --base-ref <ref>` chooses related tests from every file the branch changed since it left the base, plus uncommitted files. A base that Git cannot find gives the verdict `unknown`, never "not needed".
- **AC-3**: `agtoosa test scope --run` runs the chosen tests and exits with their result. After a pass, a second run on the same code says so and starts no tests. A failed run, another test selection, or any change to code, tests or configuration runs them again.
- **AC-4**: `agtoosa review` without a base accepts a spec that this branch archived in an earlier commit as the owner of a follow-up fix. A spec that was archived before the branch started still owns nothing, and the check never downloads anything.
- **AC-5**: The `ag-ship` skill says not to run the full suite locally, runs the branch's related tests, opens the pull request while the story is still active, archives it only after CI is green, and lets GitHub merge when the required checks pass.

## 3. Tasks

- [x] **Task 1.1**: Do: Let callers of `compute_impact` leave out the spectral part, and do so in the branch review and the pull request bot. Change only: `agtoosa/graph/query.py`, `agtoosa/review/intelligence.py`, `agtoosa/review/pr_bot.py`, `tests/test_branch_review_speed.py`. Leave alone: the output of `agtoosa graph impact`. Test: same dependents with and without it, and a review that never builds a spectral engine. Done when: `python -m pytest -q tests/test_branch_review_speed.py` passes. Criteria: AC-1.
- [x] **Task 2.1**: Do: Add `--base-ref` and `--run` to `agtoosa test scope` and remember a pass by a fingerprint of the code. Change only: `agtoosa/workflow/testing_scope.py`, `agtoosa/cli/hygiene_cmds.py`, `agtoosa/cli/commands/operations.py`, `docs/framework-safety.md`, `tests/test_branch_test_scope.py`. Leave alone: the rules that classify files. Test: committed and uncommitted changes, unknown base, pass, repeat, failure and edit. Done when: `python -m pytest -q tests/test_branch_test_scope.py tests/test_framework_safety.py` passes. Criteria: AC-2, AC-3.
- [x] **Task 3.1**: Do: Count specs archived on this branch when the review has no base. Change only: `agtoosa/workflow/spec_drift.py`, `agtoosa/review/intelligence.py`, `docs/spec-drift.md`, `tests/test_spec_drift.py`. Leave alone: the rule for older archived specs. Test: late fix after an archive commit, older archive, no remote. Done when: `python -m pytest -q tests/test_spec_drift.py` passes. Criteria: AC-4.
- [x] **Task 4.1**: Do: Reorder the `ag-ship` steps and refresh the tracked copies. Change only: `agtoosa/workflow/workflow_skills.py`, `.agents/skills/ag-ship/SKILL.md`, `docs/how-it-works.md`, `tests/test_workflow_skills.py`. Leave alone: the other skills. Test: the order of the steps and the ban on a local full run. Done when: `python -m pytest -q tests/test_workflow_skills.py tests/test_docs_truth.py` passes. Criteria: AC-5.

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Remembered pass | Tampering | It only saves a local run. CI runs the full suite and never reads it. |
| Archived spec | Elevation of privilege | Only a spec archived after the branch left the default branch counts, and it must still be approved and proven. |
| Test command | Elevation of privilege | Test paths come from the repository and are passed as arguments without a shell. |

## 4. Dependencies

- None.

## Approval

- 2026-12-31: approved by Navid (spec 1dcafe9e4c3f), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_branch_review_speed.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_branch_test_scope.py tests/test_framework_safety.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_spec_drift.py` passed (exit 0)
- 2026-12-31 Task 4.1: `python -m pytest -q tests/test_workflow_skills.py tests/test_docs_truth.py` passed (exit 0)
