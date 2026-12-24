# DEV-293: ag-ship releases and merges without asking

> **Cycle:** DEV-293  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

`ag-ship` stopped to ask for a go-ahead before releasing, and left committing and merging to the person.

## 1. Goal Contract

- Outcome: once readiness passes, `ag-ship` releases, commits and merges into `main` on its own.
- Success proof: `tests/test_workflow_skills.py` passes.

## 2. Acceptance Criteria

- **AC-1**: The `ag-ship` and `agi-ship` skills ask for no approval, commit and merge into `main` when CI is green, keep the readiness check, never bypass branch protection, and leave deploying to a person.

## 3. Tasks

- [x] **Task 1.1**: Rewrite the two ship skills in `agtoosa/workflow/workflow_skills.py` and regenerate the installed copies (AC-1).

## Approval

- 2026-12-23: requested by Navid in chat
- 2026-12-23: approved by Navid (spec e48cad35fc37)

## Evidence

- 2026-12-23 Task 1.1: `python -m pytest -q tests/test_workflow_skills.py` passed (exit 0)
