# DEV-183: Token and cost usage reporting by model

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#40](https://github.com/sky2464/Agtoosa/issues/40)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** `agtoosa economics report` now includes a per-model breakdown.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Each model's turns, tokens by kind and relative cost are shown.
- **AC-2**: Turns without a model are grouped as unknown.
- **AC-3**: The per-model costs add up to the total.

## 3. Tasks

- [x] **Task 183.1**: Read the model from transcripts
- [x] **Task 183.2**: Per-model rollup
- [x] **Task 183.3**: Tests

---

## 5. Delivered

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.
