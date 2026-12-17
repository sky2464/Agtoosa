# DEV-189: Plan integrity checks: one truth, nothing drops, can't drift

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#46](https://github.com/sky2464/Agtoosa/issues/46)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** Plan health covers one truth and drift; `agtoosa integrity --since <ref>` adds the nothing-drops check.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A story that vanished from the Master-Plan without a Done spec is reported.
- **AC-2**: Done stories are not reported.
- **AC-3**: Refs are validated.

## 3. Tasks

- [x] **Task 189.1**: Compare Master-Plan ids across a ref
- [x] **Task 189.2**: Command
- [x] **Task 189.3**: Tests

---

## 5. Delivered

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.
