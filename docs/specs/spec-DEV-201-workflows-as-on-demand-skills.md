# DEV-201: Workflows as on-demand skills — shrink what loads up front

> **Cycle:** DEV-201  
> **Status:** ✅ Done  
> **Type:** story

---

## 1. Goal Contract

- Outcome: Workflow skills install as portable on-demand `SKILL.md` files and report their up-front context cost.
- Success proof: `agtoosa skill install --workflows` writes the `/ag-*` and `/agi-*` skills and `agtoosa skill list` shows their names and cost.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa skill install --workflows` writes `ag/SKILL.md` and `ag-plan/SKILL.md` under the selected target and `agtoosa skill list` lists each skill name.

## 3. Tasks

- [x] **Task 1.1**: Add the workflow skill catalog, installer and listing with tests.

## 4. Dependencies

DEV-200 hook guard layer.

## 5. Delivered

Docs: docs/simple-flow.md. Tests: tests/test_workflow_skills.py, tests/test_universal_skill.py.
