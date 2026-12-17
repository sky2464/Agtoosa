# DEV-259: What-if analysis on the plan

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#147](https://github.com/sky2464/Agtoosa/issues/147)

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan what-if --slip|--drop|--add` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The same inputs give the same output.
- **AC-2**: The plan files are unchanged after a run.
- **AC-3**: Changed dates, critical path and overloaded people are shown.

## 3. Tasks

- [x] **Task 259.1**: Apply slip, drop and add to a copy
- [x] **Task 259.2**: Diff schedules and capacity
- [x] **Task 259.3**: Tests for determinism and read-only behaviour

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
