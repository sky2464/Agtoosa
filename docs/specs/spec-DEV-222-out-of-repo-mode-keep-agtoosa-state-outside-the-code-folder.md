# DEV-222: Out-of-repo mode — keep AgToosa state outside the code folder

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#78](https://github.com/sky2464/Agtoosa/issues/78)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa state externalize|internalize|status` moves .agtoosa behind a symlink to a folder outside the repository.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The target must be outside the repository and empty.
- **AC-2**: Moving out and back loses nothing.
- **AC-3**: Failure to create the symlink restores the original folder.

## 3. Tasks

- [x] **Task 222.1**: Externalize and internalize
- [x] **Task 222.2**: Status
- [x] **Task 222.3**: Tests

---

## 5. Delivered

Docs: docs/setup-tools.md. Tests: tests/test_setup.py.
