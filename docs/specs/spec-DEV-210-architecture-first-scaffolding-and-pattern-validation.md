# DEV-210: Architecture-first scaffolding and pattern validation

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#66](https://github.com/sky2464/Agtoosa/issues/66)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** `agtoosa scaffold patterns|init|validate` creates a layered, hexagonal or CLI skeleton and checks imports point inward.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Init writes layer folders, a README per layer, docs/architecture.md and the chosen pattern, and refuses to overwrite.
- **AC-2**: Validate reports an import that points outward and a missing layer.
- **AC-3**: A clean skeleton validates with no findings.

## 3. Tasks

- [x] **Task 210.1**: Pattern table
- [x] **Task 210.2**: Init
- [x] **Task 210.3**: Import-direction validator
- [x] **Task 210.4**: Tests

---

## 5. Delivered

Docs: docs/insight-tools.md. Tests: tests/test_insight.py.
