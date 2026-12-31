# DEV-372: Explicit MCP tool failure results

> **Cycle:** DEV-372  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 11 at 75a561c: Define a typed failure contract retaining successful text payloads; Mark handled caption and federation errors and other tool failures with isError while retaining redaction; Verify success, ordinary empty results and handled and unhandled errors over the protocol.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Explicit MCP tool failure results for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_mcp_result_contract.py -q; python -m pytest tests/test_mcp_result_contract.py -q; python -m pytest tests/test_mcp.py tests/test_mcp_result_contract.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Define a typed failure contract retaining successful text payloads.
- **AC-2**: Mark handled caption and federation errors and other tool failures with isError while retaining redaction.
- **AC-3**: Verify success, ordinary empty results and handled and unhandled errors over the protocol.

## 3. Tasks

- [x] **Task 1.1**: Do: Define a typed failure contract retaining successful text payloads. Change only: `agtoosa/mcp/results.py`, `tests/test_mcp_result_contract.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_mcp_result_contract.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Mark handled caption and federation errors and other tool failures with isError while retaining redaction. Change only: `agtoosa/mcp/server.py`, `agtoosa/mcp/results.py`, `tests/test_mcp_result_contract.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_mcp_result_contract.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Verify success, ordinary empty results and handled and unhandled errors over the protocol. Change only: `agtoosa/mcp/server.py`, `tests/test_mcp.py`, `tests/test_mcp_result_contract.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_mcp.py tests/test_mcp_result_contract.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Define a typed failure contract retaining successful text payloads | 1.1 | — | `agtoosa/mcp/results.py`, `tests/test_mcp_result_contract.py` | `python -m pytest tests/test_mcp_result_contract.py -q` | builder | standard |
| WP-2 | Mark handled caption and federation errors and other tool failures with isError while retaining redaction | 1.2 | WP-1 | `agtoosa/mcp/server.py`, `agtoosa/mcp/results.py`, `tests/test_mcp_result_contract.py` | `python -m pytest tests/test_mcp_result_contract.py -q` | builder | standard |
| WP-3 | Verify success | 1.3 | WP-1, WP-2 | `agtoosa/mcp/server.py`, `tests/test_mcp.py`, `tests/test_mcp_result_contract.py` | `python -m pytest tests/test_mcp.py tests/test_mcp_result_contract.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec c87858d20f6d), recorded by an agent
- 2026-12-31: approved by Perplexity (spec dcd324611fc9), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_mcp_result_contract.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_mcp_result_contract.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_mcp.py tests/test_mcp_result_contract.py -q` passed (exit 0)
