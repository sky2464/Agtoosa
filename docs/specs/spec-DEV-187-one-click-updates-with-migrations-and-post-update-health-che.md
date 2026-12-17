# DEV-187: One-click updates with migrations and post-update health check

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#44](https://github.com/sky2464/Agtoosa/issues/44)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** Existing `doctor --migrate` covers policy and graph; plan and maintainer state files now carry a schema version that is checked, stamped and refused when newer.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: State written by a newer AgToosa is refused, never migrated.
- **AC-2**: Unversioned state is stamped with a backup.
- **AC-3**: The health check runs right after migration.

## 3. Tasks

- [x] **Task 187.1**: Register JSON state files with supported versions
- [x] **Task 187.2**: Stamp old files and refuse newer ones
- [x] **Task 187.3**: Tests

---

## 5. Delivered

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.
