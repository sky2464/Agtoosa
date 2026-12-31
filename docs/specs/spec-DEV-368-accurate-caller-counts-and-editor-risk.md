# DEV-368: Accurate caller counts and editor risk

> **Cycle:** DEV-368  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 5 at 75a561c: Select distinct incoming calls and distinguish containment and verification in typed fixtures; Use real caller counts for symbol risk and top callers including zero callers; Verify stable JSON keys and risk thresholds with duplicate and mixed relationships.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Accurate caller counts and editor risk for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_caller_metrics.py -q; python -m pytest tests/test_caller_metrics.py -q; python -m pytest tests/test_graph_symbol_contract.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Select distinct incoming calls and distinguish containment and verification in typed fixtures.
- **AC-2**: Use real caller counts for symbol risk and top callers including zero callers.
- **AC-3**: Verify stable JSON keys and risk thresholds with duplicate and mixed relationships.

## 3. Tasks

- [x] **Task 1.1**: Do: Select distinct incoming calls and distinguish containment and verification in typed fixtures. Change only: `agtoosa/graph/caller_metrics.py`, `tests/test_caller_metrics.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_caller_metrics.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Use real caller counts for symbol risk and top callers including zero callers. Change only: `agtoosa/cli/graph_cmd.py`, `agtoosa/graph/caller_metrics.py`, `tests/test_caller_metrics.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_caller_metrics.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Verify stable JSON keys and risk thresholds with duplicate and mixed relationships. Change only: `agtoosa/cli/graph_cmd.py`, `tests/test_graph_symbol_contract.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_graph_symbol_contract.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Select distinct incoming calls and distinguish containment and verification in typed fixtures | 1.1 | — | `agtoosa/graph/caller_metrics.py`, `tests/test_caller_metrics.py` | `python -m pytest tests/test_caller_metrics.py -q` | builder | standard |
| WP-2 | Use real caller counts for symbol risk and top callers including zero callers | 1.2 | WP-1 | `agtoosa/cli/graph_cmd.py`, `agtoosa/graph/caller_metrics.py`, `tests/test_caller_metrics.py` | `python -m pytest tests/test_caller_metrics.py -q` | builder | standard |
| WP-3 | Verify stable JSON keys and risk thresholds with duplicate and mixed relationships | 1.3 | WP-1, WP-2 | `agtoosa/cli/graph_cmd.py`, `tests/test_graph_symbol_contract.py` | `python -m pytest tests/test_graph_symbol_contract.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 8e58237d3100), recorded by an agent
- 2026-12-31: approved by Perplexity (spec a4044568aeb4), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_caller_metrics.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_caller_metrics.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_graph_symbol_contract.py -q` passed (exit 0)
