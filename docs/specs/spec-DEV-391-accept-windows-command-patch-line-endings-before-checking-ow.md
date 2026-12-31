# DEV-391: Accept Windows command patch line endings before checking owned files

> **Cycle:** DEV-391  
> **Status:** Build-ready  
> **Target version:** 0.1.0  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Windows CI on PR #344 reported no changed file for the command patch. Windows text stdout uses CRLF, while the patch line validator expects LF.

### Asked and answered

- **Q1**: How far should the release work go? **Answer:** "do all and don't stop untill no tasks left and shiped".

### Assumptions

- **Assumptions accepted by the person:** finish the release after all gates pass. Treat paired CRLF as a transport newline, not a reason to skip validation.

## 1. Goal Contract

- Outcome: Verify the same text patch from a Windows CLI and a POSIX CLI.
- Success proof: Run python -m pytest tests/test_hybrid_agents.py tests/test_routed_dispatch.py -q

## 2. Acceptance Criteria

- **AC-1**: CRLF command output SHALL apply to owned files and still require all dispatch checks.
- **AC-2**: Mixed or forbidden destinations SHALL not change unowned paths.

## 3. Tasks

- [x] **Task 1.1**: Normalize CRLF transport in `agtoosa/workflow/hybrid_agents.py` and test both outcomes in `tests/test_hybrid_agents.py` and `tests/test_routed_dispatch.py`. Leave ownership and verification checks in place. Done when `python -m pytest tests/test_hybrid_agents.py tests/test_routed_dispatch.py -q` passes (AC-1, AC-2).

## 4. Dependencies

- Depends on: DEV-384, DEV-387.

## Approval

- 2026-12-31: approved by Perplexity (spec 18ad8c946df6), recorded by an agent
- 2026-12-31: approved by Perplexity (spec 2a31775bd98b), recorded by an agent

## Amendments

- 2026-12-31: Mark existing task paths as code so the ownership gate resolves them; no scope or criteria changed. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_hybrid_agents.py tests/test_routed_dispatch.py -q` passed (exit 0)
