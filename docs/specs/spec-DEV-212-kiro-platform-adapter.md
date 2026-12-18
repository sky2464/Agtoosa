# DEV-212: Kiro platform adapter

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#68](https://github.com/sky2464/Agtoosa/issues/68)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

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
