# DEV-374: Batch graph and telemetry lookups

> **Cycle:** DEV-374  
> **Status:** Build-ready  
> **Target version:** 0.0.9  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 15, 16 at 75a561c: Provide bulk dependencies, neighbors, caller and node retrieval equivalent to individual queries; Batch incremental indexing and symbol lookups and skip unnecessary clean rebuild queries; enforce bounded query counts; Batch telemetry lookup while preserving rankings and verify query counts on larger fixtures.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Batch graph and telemetry lookups for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_graph_batch_queries.py -q; python -m pytest tests/test_index_performance.py -q; python -m pytest tests/test_telemetry.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Provide bulk dependencies, neighbors, caller and node retrieval equivalent to individual queries.
- **AC-2**: Batch incremental indexing and symbol lookups and skip unnecessary clean rebuild queries; enforce bounded query counts.
- **AC-3**: Batch telemetry lookup while preserving rankings and verify query counts on larger fixtures.

## 3. Tasks

- [x] **Task 1.1**: Do: Provide bulk dependencies, neighbors, caller and node retrieval equivalent to individual queries. Change only: `agtoosa/graph/store.py`, `tests/test_graph_batch_queries.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_graph_batch_queries.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Batch incremental indexing and symbol lookups and skip unnecessary clean rebuild queries; enforce bounded query counts. Change only: `agtoosa/parser/__init__.py`, `agtoosa/graph/caller_metrics.py`, `agtoosa/cli/graph_cmd.py`, `tests/test_index_performance.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_index_performance.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Batch telemetry lookup while preserving rankings and verify query counts on larger fixtures. Change only: `agtoosa/observability/ingester.py`, `tests/test_telemetry.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_telemetry.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: DEV-366, DEV-368.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Provide bulk dependencies | 1.1 | — | `agtoosa/graph/store.py`, `tests/test_graph_batch_queries.py` | `python -m pytest tests/test_graph_batch_queries.py -q` | builder | standard |
| WP-2 | Batch incremental indexing and symbol lookups and skip unnecessary clean rebuild queries | 1.2 | WP-1 | `agtoosa/parser/__init__.py`, `agtoosa/graph/caller_metrics.py`, `agtoosa/cli/graph_cmd.py`, `tests/test_index_performance.py` | `python -m pytest tests/test_index_performance.py -q` | builder | standard |
| WP-3 | Batch telemetry lookup while preserving rankings and verify query counts on larger fixtures | 1.3 | WP-1 | `agtoosa/observability/ingester.py`, `tests/test_telemetry.py` | `python -m pytest tests/test_telemetry.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 2ab686a53dcd), recorded by an agent
- 2026-12-31: approved by Perplexity (spec e0ec4e51db99), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_graph_batch_queries.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_index_performance.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_telemetry.py -q` passed (exit 0)
