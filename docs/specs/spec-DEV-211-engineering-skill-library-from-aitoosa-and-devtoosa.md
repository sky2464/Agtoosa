# DEV-211: Engineering skill library from AiToosa and DevToosa

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#67](https://github.com/sky2464/Agtoosa/issues/67)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa skills list|show|install` offers a built-in library of engineering skills.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: At least twenty skills ship, each with valid front matter.
- **AC-2**: Installing is explicit, undoable and limited to .agtoosa/skills.
- **AC-3**: Unknown names are refused.

## 3. Tasks

- [x] **Task 211.1**: Write the library
- [x] **Task 211.2**: List, show and install commands
- [x] **Task 211.3**: Tests

---

## 5. Delivered

Docs: docs/setup-tools.md. Tests: tests/test_setup.py.
