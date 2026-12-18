# DEV-187: One-click updates with migrations and post-update health check

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#44](https://github.com/sky2464/Agtoosa/issues/44)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-187.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-187.md).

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

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
| AC-004 | restored | Restored as AC-7 (Should) |
