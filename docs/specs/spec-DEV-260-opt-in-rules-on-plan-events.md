# DEV-260: Opt-in rules on plan events

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#148](https://github.com/sky2464/Agtoosa/issues/148)

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan rules run [--dry-run]` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A rule cannot trigger itself in a loop (validated, and one pass per run).
- **AC-2**: Every run is logged with rule, trigger and result in an append-only log.
- **AC-3**: Rules are off by default and allow only set_status, add_task and notice; no shell actions.

## 3. Tasks

- [x] **Task 260.1**: Rule file validation
- [x] **Task 260.2**: Event detection from the change between plan snapshots
- [x] **Task 260.3**: Dry run and append-only log
- [x] **Task 260.4**: Tests

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
