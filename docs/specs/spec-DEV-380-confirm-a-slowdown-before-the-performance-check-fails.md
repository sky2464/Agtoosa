# DEV-380: Confirm a slowdown before the performance check fails

> **Cycle:** DEV-380  
> **Status:** Build-ready  
> **Target version:** 0.0.11  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The performance check failed twice on pull request #339, naming different microsecond functions each time; the pull request did not change most of them.
- On a loaded Mac, identical code compared with itself was reported as slower in 18 of 20 comparisons.
- `story_order` really was slower after DEV-379: its regular expression was named in both runs.

### Asked and answered

- **Q1**: Pull request #339 fails only the performance check. Fix the check as its own story, merge 0.0.10 now, or stop? — **Answer:** "1 and 2"

### Assumptions

- **Assumptions accepted by the person:** "1 and 2"
- A slowdown only just over 10% can now pass if one of the four extra rounds lands under the limit. That is the price of not failing on noise; larger slowdowns still fail.
- `--strict` and the 10% limit do not change.

## 1. Goal Contract

- Outcome: The performance check fails only on slowdowns that repeat, so identical code no longer turns a pull request red
- Success proof: Tests of the confirmation rounds and a green performance check on the pull request

## 2. Acceptance Criteria

- **AC-1**: When a target is over the threshold, the check SHALL measure both revisions again, up to four rounds with the first runner alternating, and SHALL count it as slower only when every round is over the threshold; an invalid new measurement SHALL clear nothing.
- **AC-2**: The usual story ids SHALL sort without the regular expression and in the same order as before.

## 3. Tasks

- [x] **Task 1.1**: Do: measure a slower target again before it fails the check. Change only: `agtoosa/benchmark/harness.py`, `agtoosa/cli/lifecycle_cmd.py`, `docs/power-users.md`, `tests/test_benchmark_confirmation.py`. Leave alone: the 10% limit and strict mode. Test: `tests/test_benchmark_confirmation.py`. Done when `python -m pytest tests/test_benchmark_confirmation.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: sort usual story ids without the regular expression. Change only: `agtoosa/core/story_ids.py`. Leave alone: the sort order. Test: `tests/test_benchmark_confirmation.py`. Done when `python -m pytest tests/test_benchmark_confirmation.py tests/test_existing_project_results.py -q` passes (AC-2).

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-31: approved by Perplexity (spec ad170049ba65), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_benchmark_confirmation.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_benchmark_confirmation.py tests/test_existing_project_results.py -q` passed (exit 0)
