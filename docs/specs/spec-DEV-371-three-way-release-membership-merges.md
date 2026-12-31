# DEV-371: Three-way release membership merges

> **Cycle:** DEV-371  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 10 at 75a561c: Resolve concurrent additions and removals against the common base without restoring removed stories; Preserve cross-version moves and flag incompatible destinations for manual resolution; Verify unique membership and correct progress in real disposable Git merges.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Three-way release membership merges for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_plan_merge.py -q; python -m pytest tests/test_release_membership_merge.py -q; python -m pytest tests/test_plan_merge.py tests/test_plan_json_merge.py tests/test_release_membership_merge.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Resolve concurrent additions and removals against the common base without restoring removed stories.
- **AC-2**: Preserve cross-version moves and flag incompatible destinations for manual resolution.
- **AC-3**: Verify unique membership and correct progress in real disposable Git merges.

## 3. Tasks

- [x] **Task 1.1**: Do: Resolve concurrent additions and removals against the common base without restoring removed stories. Change only: `agtoosa/workflow/plan_merge.py`, `tests/test_plan_merge.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_plan_merge.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Preserve cross-version moves and flag incompatible destinations for manual resolution. Change only: `agtoosa/workflow/plan_merge.py`, `tests/test_release_membership_merge.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_release_membership_merge.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Verify unique membership and correct progress in real disposable Git merges. Change only: `agtoosa/workflow/plan_merge.py`, `tests/test_plan_merge.py`, `tests/test_plan_json_merge.py`, `tests/test_release_membership_merge.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_plan_merge.py tests/test_plan_json_merge.py tests/test_release_membership_merge.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Resolve concurrent additions and removals against the common base without restoring removed stories | 1.1 | — | `agtoosa/workflow/plan_merge.py`, `tests/test_plan_merge.py` | `python -m pytest tests/test_plan_merge.py -q` | builder | standard |
| WP-2 | Preserve cross-version moves and flag incompatible destinations for manual resolution | 1.2 | WP-1 | `agtoosa/workflow/plan_merge.py`, `tests/test_release_membership_merge.py` | `python -m pytest tests/test_release_membership_merge.py -q` | builder | standard |
| WP-3 | Verify unique membership and correct progress in real disposable Git merges | 1.3 | WP-1, WP-2 | `agtoosa/workflow/plan_merge.py`, `tests/test_plan_merge.py`, `tests/test_plan_json_merge.py`, `tests/test_release_membership_merge.py` | `python -m pytest tests/test_plan_merge.py tests/test_plan_json_merge.py tests/test_release_membership_merge.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec bea96b5cd3e2), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 5dd72b250d5b), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `env -u GIT_CONFIG_COUNT python -m pytest tests/test_plan_merge.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `env -u GIT_CONFIG_COUNT python -m pytest tests/test_release_membership_merge.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_plan_merge.py tests/test_plan_json_merge.py tests/test_release_membership_merge.py -q` passed (exit 0)
