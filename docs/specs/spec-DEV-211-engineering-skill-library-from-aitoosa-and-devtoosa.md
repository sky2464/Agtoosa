# DEV-211: Engineering skill library from AiToosa and DevToosa

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#67](https://github.com/sky2464/Agtoosa/issues/67)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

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
