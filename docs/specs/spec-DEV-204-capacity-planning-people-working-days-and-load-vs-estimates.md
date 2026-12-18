# DEV-204: Capacity planning — people, working days and load vs estimates

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#60](https://github.com/sky2464/Agtoosa/issues/60)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan capacity` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Available days respect part-time rates, days off and holidays.
- **AC-2**: Load counts estimated, unfinished stories assigned to a person with a due date in range; overload is flagged.
- **AC-3**: Unestimated stories are listed, never silently counted as zero.

## 3. Tasks

- [x] **Task 204.1**: Model people with days per week and days off
- [x] **Task 204.2**: Compute availability and load per person
- [x] **Task 204.3**: Tests for part-time, days off and overload

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
