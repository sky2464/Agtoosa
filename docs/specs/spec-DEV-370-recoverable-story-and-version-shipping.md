# DEV-370: Recoverable story and version shipping

> **Cycle:** DEV-370  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 6 at 75a561c: Stage multi-file changes and support recovery without overwriting unrelated edits; Use the transaction for archive, changelog, plan and version close operations; Inject failure at each write or move and demonstrate rollback or repeatable recovery with a single entry and valid links.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Recoverable story and version shipping for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_release_transaction.py -q; python -m pytest tests/test_phase_workflow.py tests/test_release_plan.py -q; python -m pytest tests/test_release_transaction.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Stage multi-file changes and support recovery without overwriting unrelated edits.
- **AC-2**: Use the transaction for archive, changelog, plan and version close operations.
- **AC-3**: Inject failure at each write or move and demonstrate rollback or repeatable recovery with a single entry and valid links.

## 3. Tasks

- [x] **Task 1.1**: Do: Stage multi-file changes and support recovery without overwriting unrelated edits. Change only: `agtoosa/workflow/release_transaction.py`, `tests/test_release_transaction.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_release_transaction.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Use the transaction for archive, changelog, plan and version close operations. Change only: `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/release_plan.py`, `agtoosa/workflow/release_transaction.py`, `tests/test_phase_workflow.py`, `tests/test_release_plan.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_phase_workflow.py tests/test_release_plan.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Inject failure at each write or move and demonstrate rollback or repeatable recovery with a single entry and valid links. Change only: `agtoosa/workflow/release_transaction.py`, `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/release_plan.py`, `tests/test_release_transaction.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_release_transaction.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Stage multi-file changes and support recovery without overwriting unrelated edits | 1.1 | — | `agtoosa/workflow/release_transaction.py`, `tests/test_release_transaction.py` | `python -m pytest tests/test_release_transaction.py -q` | builder | standard |
| WP-2 | Use the transaction for archive | 1.2 | WP-1 | `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/release_plan.py`, `agtoosa/workflow/release_transaction.py`, `tests/test_phase_workflow.py`, `tests/test_release_plan.py` | `python -m pytest tests/test_phase_workflow.py tests/test_release_plan.py -q` | builder | standard |
| WP-3 | Inject failure at each write or move and demonstrate rollback or repeatable recovery with a single entry and valid links | 1.3 | WP-1, WP-2 | `agtoosa/workflow/release_transaction.py`, `agtoosa/workflow/ship_phase.py`, `agtoosa/workflow/release_plan.py`, `tests/test_release_transaction.py` | `python -m pytest tests/test_release_transaction.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 14056b0f11f5), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 55e70334e4b2), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `env -u GIT_CONFIG_COUNT python -m pytest tests/test_release_transaction.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_phase_workflow.py tests/test_release_plan.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_release_transaction.py -q` passed (exit 0)
