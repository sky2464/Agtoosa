# DEV-212: Kiro platform adapter

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#68](https://github.com/sky2464/Agtoosa/issues/68)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** The adapter list includes Kiro with steering file .kiro/steering/agtoosa.md.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Install is idempotent and keeps the user's own text.
- **AC-2**: A fresh file starts with always-included front matter.
- **AC-3**: The committed compatibility matrix is regenerated.

## 3. Tasks

- [x] **Task 212.1**: Add the platform
- [x] **Task 212.2**: Regenerate the matrix
- [x] **Task 212.3**: Tests

---

## 5. Delivered

Docs: docs/setup-tools.md. Tests: tests/test_setup.py.
