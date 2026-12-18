# DEV-216: User-global install — AgToosa available in every repo without per-repo files

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#72](https://github.com/sky2464/Agtoosa/issues/72)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa global install|status|uninstall` manages the rules block in user-level agent files.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Only the managed block is written and removed; the user's text is kept.
- **AC-2**: Repositories are never touched.
- **AC-3**: Platforms with no documented user-level file are reported, not guessed.

## 3. Tasks

- [x] **Task 216.1**: Map platforms to user-level files
- [x] **Task 216.2**: Install, status and uninstall
- [x] **Task 216.3**: Tests with a temporary home

---

## 5. Delivered

Docs: docs/setup-tools.md. Tests: tests/test_setup.py.
