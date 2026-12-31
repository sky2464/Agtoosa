# DEV-377: Modular MCP and interface parity

> **Cycle:** DEV-377  
> **Status:** Build-ready  
> **Target version:** 0.0.9  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 18, 19 at 75a561c: Capture listing, invocation, resource and failure contracts before extraction; Separate transport, registry and domain handlers while preserving tool names and response schemas; Verify shared results and error behavior across CLI, MCP, Studio and editor consumers.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Modular MCP and interface parity for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_mcp_contracts.py -q; python -m pytest tests/test_mcp_contracts.py -q; python -m pytest tests/test_interface_parity.py tests/test_mcp_contracts.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Capture listing, invocation, resource and failure contracts before extraction.
- **AC-2**: Separate transport, registry and domain handlers while preserving tool names and response schemas.
- **AC-3**: Verify shared results and error behavior across CLI, MCP, Studio and editor consumers.

## 3. Tasks

- [x] **Task 1.1**: Do: Capture listing, invocation, resource and failure contracts before extraction. Change only: `tests/test_mcp_contracts.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_mcp_contracts.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Separate transport, registry and domain handlers while preserving tool names and response schemas. Change only: `agtoosa/mcp/server.py`, `agtoosa/mcp/transport.py`, `agtoosa/mcp/registry.py`, `agtoosa/mcp/tools/`, `tests/test_mcp_contracts.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_mcp_contracts.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Verify shared results and error behavior across CLI, MCP, Studio and editor consumers. Change only: `tests/test_interface_parity.py`, `tests/test_mcp_contracts.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_interface_parity.py tests/test_mcp_contracts.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: DEV-368, DEV-372, DEV-373.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Capture listing | 1.1 | — | `tests/test_mcp_contracts.py` | `python -m pytest tests/test_mcp_contracts.py -q` | builder | standard |
| WP-2 | Separate transport | 1.2 | WP-1 | `agtoosa/mcp/server.py`, `agtoosa/mcp/transport.py`, `agtoosa/mcp/registry.py`, `agtoosa/mcp/tools/`, `tests/test_mcp_contracts.py` | `python -m pytest tests/test_mcp_contracts.py -q` | builder | standard |
| WP-3 | Verify shared results and error behavior across CLI | 1.3 | WP-1, WP-2 | `tests/test_interface_parity.py`, `tests/test_mcp_contracts.py` | `python -m pytest tests/test_interface_parity.py tests/test_mcp_contracts.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 7857742aee64), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 86c5f22f2d52), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_mcp_contracts.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_mcp_contracts.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_interface_parity.py tests/test_mcp_contracts.py -q` passed (exit 0)
