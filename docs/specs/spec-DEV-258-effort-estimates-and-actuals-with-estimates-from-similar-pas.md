# DEV-258: Effort estimates and actuals, with estimates from similar past work

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#146](https://github.com/sky2464/Agtoosa/issues/146)

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan estimate|errors` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A suggestion always names its source tasks and says so when there are too few.
- **AC-2**: Nothing requires an estimate.
- **AC-3**: Estimate error over time is reported.

## 3. Tasks

- [x] **Task 258.1**: Optional estimate and actual per story
- [x] **Task 258.2**: Suggest from the closest finished stories
- [x] **Task 258.3**: Report estimate error and bias
- [x] **Task 258.4**: Tests

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
