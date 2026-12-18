# DEV-203: Story dependencies with auto-scheduling and critical path

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#59](https://github.com/sky2464/Agtoosa/issues/59)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan check|schedule|set` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Earliest start and finish come from dependencies, working days and holidays.
- **AC-2**: A dependency cycle is rejected naming the cycle, and unknown dependencies are rejected.
- **AC-3**: The critical path is reported; unestimated stories are assumed one day and flagged.

## 3. Tasks

- [x] **Task 203.1**: Validate the plan and detect cycles
- [x] **Task 203.2**: Schedule with working days and holidays
- [x] **Task 203.3**: Compute the critical path
- [x] **Task 203.4**: Tests for cycles, weekends, holidays and done dependencies

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
