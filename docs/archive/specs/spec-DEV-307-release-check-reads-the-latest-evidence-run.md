# DEV-307: Release check reads the latest evidence run

> **Cycle:** DEV-307  
> **Status:** ✅ Shipped  
> **Type:** story

---

## 1. Goal Contract

- Outcome: A criterion that was run again is no longer blocked by a file hash recorded by an older run, so release readiness reflects the current proof
- Success proof: `tests/test_verified_workflow_g.py` passes, and the fingerprint gate reports only the criterion whose latest run cites a changed file

## 2. Acceptance Criteria

- **AC-1**: The cited-file check reads only the latest run of each criterion, and a later claim does not hide a stale run

## 3. Tasks

- [x] **Task 1.1**: Judge only the latest run of each criterion in `agtoosa/workflow/verify.py`, proven in `tests/test_verified_workflow_g.py`, and say so in `docs/verify-gates.md` (AC-1)

## 4. Dependencies

- None recorded.

## Evidence

- 2026-12-23: `tests/test_verified_workflow_g.py` covers AC-1

## Approval

- 2026-12-23: approved by Navid (spec ce6f14979a76)
