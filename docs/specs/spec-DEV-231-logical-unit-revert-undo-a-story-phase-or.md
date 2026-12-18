# DEV-231: Logical-unit revert — undo a story, phase or task, not a commit hash

> **Cycle:** DEV-231  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#95](https://github.com/sky2464/Agtoosa/issues/95) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Agents work in logical units. Reverting should target a story, phase or task, resolve it to commits, show the plan, and only then act.

**Source:** AgToosa-legacy [docs/AgToosa_Revert.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Revert.md); conductor's git-aware revert.

**Already in AgToosa (not to be duplicated):** `agtoosa refactor` has rollback for its own patches only.

---

## 2. Scope

- Map a unit to commits via the Master-Plan update log, task-tagged commit subjects and `git log --grep <story>`; show the resolved range first.
- Dry-run by default; refuses on a dirty tree; creates revert commits (never rewrites history); updates the plan and graph.
- Handles merged and interleaved commits by listing conflicts instead of guessing.

---

## 3. Acceptance Criteria

- **AC-1**: Reverting a task removes only its commits and marks it reopened.
- **AC-2**: Dry-run output matches the executed result.
- **AC-3**: No history rewrite on shared branches.

---

## 4. Dependencies

DEV-228 (tagged commits).

---

## 5. Delivered

Docs: docs/workflow-commands.md. Tests: tests/test_phase_workflow.py.
