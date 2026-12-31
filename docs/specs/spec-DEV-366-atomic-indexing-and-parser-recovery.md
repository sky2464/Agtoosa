# DEV-366: Atomic indexing and parser recovery

> **Cycle:** DEV-366  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 1, 2, 8 at 75a561c: Reject truncated discovery before calculating deletions; preserve the prior graph on file, byte, depth or time limits; Stage clean rebuilds and reset derived rows inside publication; failures and cancellation preserve previous snapshots and manual data; Retry recorded parse failures despite matching fingerprints and clear stale failures on exact restoration.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Atomic indexing and parser recovery for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_index_fault_tolerance.py -q; python -m pytest tests/test_index_publication.py -q; python -m pytest tests/test_index_fault_tolerance.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Reject truncated discovery before calculating deletions; preserve the prior graph on file, byte, depth or time limits.
- **AC-2**: Stage clean rebuilds and reset derived rows inside publication; failures and cancellation preserve previous snapshots and manual data.
- **AC-3**: Retry recorded parse failures despite matching fingerprints and clear stale failures on exact restoration.

## 3. Tasks

- [x] **Task 1.1**: Do: Reject truncated discovery before calculating deletions; preserve the prior graph on file, byte, depth or time limits. Change only: `agtoosa/parser/scanner.py`, `agtoosa/parser/__init__.py`, `tests/test_index_fault_tolerance.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_index_fault_tolerance.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Stage clean rebuilds and reset derived rows inside publication; failures and cancellation preserve previous snapshots and manual data. Change only: `agtoosa/parser/__init__.py`, `agtoosa/graph/store.py`, `tests/test_index_publication.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_index_publication.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Retry recorded parse failures despite matching fingerprints and clear stale failures on exact restoration. Change only: `agtoosa/parser/__init__.py`, `tests/test_index_fault_tolerance.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_index_fault_tolerance.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Reject truncated discovery before calculating deletions | 1.1 | — | `agtoosa/parser/scanner.py`, `agtoosa/parser/__init__.py`, `tests/test_index_fault_tolerance.py` | `python -m pytest tests/test_index_fault_tolerance.py -q` | builder | standard |
| WP-2 | Stage clean rebuilds and reset derived rows inside publication | 1.2 | WP-1 | `agtoosa/parser/__init__.py`, `agtoosa/graph/store.py`, `tests/test_index_publication.py` | `python -m pytest tests/test_index_publication.py -q` | builder | standard |
| WP-3 | Retry recorded parse failures despite matching fingerprints and clear stale failures on exact restoration | 1.3 | WP-1, WP-2 | `agtoosa/parser/__init__.py`, `tests/test_index_fault_tolerance.py` | `python -m pytest tests/test_index_fault_tolerance.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 801f9b1bce15), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 2809974f765b), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_index_fault_tolerance.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_index_publication.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_index_fault_tolerance.py -q` passed (exit 0)
