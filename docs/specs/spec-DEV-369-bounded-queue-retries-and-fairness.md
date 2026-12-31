# DEV-369: Bounded queue retries and fairness

> **Cycle:** DEV-369  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 7 at 75a561c: Treat zero or invalid reset intervals as a positive delay with a fixed clock; Bound persistent rate limits while preserving attempt accounting, fairness and concurrency; Exercise paused drains, recovery and bounded retries with deterministic CLI tests.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Bounded queue retries and fairness for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_queue_backoff.py -q; python -m pytest tests/test_queue_backoff.py -q; python -m pytest tests/test_ops.py tests/test_queue_backoff.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Treat zero or invalid reset intervals as a positive delay with a fixed clock.
- **AC-2**: Bound persistent rate limits while preserving attempt accounting, fairness and concurrency.
- **AC-3**: Exercise paused drains, recovery and bounded retries with deterministic CLI tests.

## 3. Tasks

- [x] **Task 1.1**: Do: Treat zero or invalid reset intervals as a positive delay with a fixed clock. Change only: `agtoosa/workflow/run_queue.py`, `tests/test_queue_backoff.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_queue_backoff.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Bound persistent rate limits while preserving attempt accounting, fairness and concurrency. Change only: `agtoosa/workflow/run_queue.py`, `tests/test_queue_backoff.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_queue_backoff.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Exercise paused drains, recovery and bounded retries with deterministic CLI tests. Change only: `agtoosa/cli/ops_cmds.py`, `agtoosa/workflow/run_queue.py`, `tests/test_ops.py`, `tests/test_queue_backoff.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_ops.py tests/test_queue_backoff.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Treat zero or invalid reset intervals as a positive delay with a fixed clock | 1.1 | — | `agtoosa/workflow/run_queue.py`, `tests/test_queue_backoff.py` | `python -m pytest tests/test_queue_backoff.py -q` | builder | standard |
| WP-2 | Bound persistent rate limits while preserving attempt accounting | 1.2 | WP-1 | `agtoosa/workflow/run_queue.py`, `tests/test_queue_backoff.py` | `python -m pytest tests/test_queue_backoff.py -q` | builder | standard |
| WP-3 | Exercise paused drains | 1.3 | WP-1, WP-2 | `agtoosa/cli/ops_cmds.py`, `agtoosa/workflow/run_queue.py`, `tests/test_ops.py`, `tests/test_queue_backoff.py` | `python -m pytest tests/test_ops.py tests/test_queue_backoff.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec c92dad78c602), recorded by an agent
- 2026-12-31: approved by Perplexity (spec b1f6a3aec72e), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_queue_backoff.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_queue_backoff.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_ops.py tests/test_queue_backoff.py -q` passed (exit 0)
