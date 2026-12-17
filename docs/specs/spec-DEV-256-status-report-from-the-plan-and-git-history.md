# DEV-256: Status report from the plan and git history

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#144](https://github.com/sky2464/Agtoosa/issues/144)

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan report --since <date|ref>` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The report for a fixed range is reproducible (no clock in the output).
- **AC-2**: Items with no evidence are listed as unknown, not as done.
- **AC-3**: Every line cites its source (plan file, commit or spec).

## 3. Tasks

- [x] **Task 256.1**: Collect story evidence from git messages and added specs
- [x] **Task 256.2**: Group into finished, in progress, blocked, newly added, next and unknown
- [x] **Task 256.3**: Markdown and JSON output
- [x] **Task 256.4**: Tests on a fixture repository

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
