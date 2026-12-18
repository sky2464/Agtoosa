# DEV-202: Interactive plan views — board, list, timeline and portfolio over the plan

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#58](https://github.com/sky2464/Agtoosa/issues/58)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan view board|list|timeline|portfolio` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Each of the four views renders from docs/plan/plan.json without a model or network.
- **AC-2**: The timeline marks the critical path and uses the schedule from DEV-203.
- **AC-3**: An unknown view name is a clear error.

## 3. Tasks

- [x] **Task 202.1**: Render list, board, timeline and portfolio views
- [x] **Task 202.2**: Mark critical path stories on the timeline
- [x] **Task 202.3**: Tests for each view and the error case

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
