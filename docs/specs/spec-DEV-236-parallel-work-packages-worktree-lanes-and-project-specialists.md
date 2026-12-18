# DEV-236: Parallel work packages, worktree lanes and project specialists

> **Cycle:** DEV-236  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** low  
> **Tracker:** [sky2464/Agtoosa#100](https://github.com/sky2464/Agtoosa/issues/100) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Parallel agents need lanes, owners and a merge order, plus a safe fallback to sequential when the host cannot delegate.

**Source:** AgToosa-legacy [docs/AgToosa_Orchestration.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Orchestration.md), [docs/AgToosa_Specialists.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Specialists.md), [docs/AgToosa_Worktree.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Worktree.md), [docs/SPEC-FORMAT.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/SPEC-FORMAT.md); work-package DAG.

**Already in AgToosa (not to be duplicated):** Role agents and model routing exist as an issue (#39); there is no DAG, lane or worktree support.

---

## 2. Scope

- Work-package DAG in specs consumed by build: ids, dependencies, merge order, file ownership.
- `agtoosa lane create|status|merge` wraps git worktrees; never touches the main tree unasked.
- Specialist discovery and approval gate; sequential fallback.

---

## 3. Acceptance Criteria

- **AC-1**: Two packages with disjoint files build in parallel lanes and merge in order.
- **AC-2**: Overlapping ownership is rejected at plan time.
- **AC-3**: Fallback to sequential is automatic and logged.

---

## 4. Dependencies

DEV-227, #39.

---

## 5. Delivered

Docs: docs/delivery.md. Tests: tests/test_delivery.py.
