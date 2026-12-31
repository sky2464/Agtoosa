# DEV-375: Release evidence and distribution consistency

> **Cycle:** DEV-375  
> **Status:** Build-ready  
> **Target version:** 0.0.9  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 21, 22, 23, 24 at 75a561c: Compare tagged history to release assignments and report early delivery including DEV-359 without rewriting historical tags; Check package, extension and MCP version parity, exact-commit CI and verified formula assets before publication; Normalize status interpretation without losing historical IDs and verify a consistent release table and spec links.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Release evidence and distribution consistency for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_release_consistency.py -q; python -m pytest tests/test_release_workflow.py tests/test_distribution.py -q; python -m pytest tests/test_release_consistency.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Compare tagged history to release assignments and report early delivery including DEV-359 without rewriting historical tags.
- **AC-2**: Check package, extension and MCP version parity, exact-commit CI and verified formula assets before publication.
- **AC-3**: Normalize status interpretation without losing historical IDs and verify a consistent release table and spec links.

## 3. Tasks

- [x] **Task 1.1**: Do: Compare tagged history to release assignments and report early delivery including DEV-359 without rewriting historical tags. Change only: `agtoosa/workflow/release_plan.py`, `tests/test_release_consistency.py`, `docs/releasing.md`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_release_consistency.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Check package, extension and MCP version parity, exact-commit CI and verified formula assets before publication. Change only: `.github/workflows/release-binaries.yml`, `Formula/agtoosa.rb`, `RELEASING.md`, `tests/test_release_workflow.py`, `tests/test_distribution.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_release_workflow.py tests/test_distribution.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Normalize status interpretation without losing historical IDs and verify a consistent release table and spec links. Change only: `agtoosa/workflow/release_plan.py`, `agtoosa/workflow/plan_sync.py`, `tests/test_release_consistency.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_release_consistency.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: DEV-370, DEV-371.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Compare tagged history to release assignments and report early delivery including DEV-359 without rewriting historical tags | 1.1 | — | `agtoosa/workflow/release_plan.py`, `tests/test_release_consistency.py`, `docs/releasing.md` | `python -m pytest tests/test_release_consistency.py -q` | builder | standard |
| WP-2 | Check package | 1.2 | — | `.github/workflows/release-binaries.yml`, `Formula/agtoosa.rb`, `RELEASING.md`, `tests/test_release_workflow.py`, `tests/test_distribution.py` | `python -m pytest tests/test_release_workflow.py tests/test_distribution.py -q` | builder | standard |
| WP-3 | Normalize status interpretation without losing historical IDs and verify a consistent release table and spec links | 1.3 | WP-1, WP-2 | `agtoosa/workflow/release_plan.py`, `agtoosa/workflow/plan_sync.py`, `tests/test_release_consistency.py` | `python -m pytest tests/test_release_consistency.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec b2422acf1b7b), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 3fc4e0afe4c0), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_release_consistency.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_release_workflow.py tests/test_distribution.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_release_consistency.py -q` passed (exit 0)
