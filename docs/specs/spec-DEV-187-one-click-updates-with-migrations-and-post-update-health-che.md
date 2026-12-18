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

- **AC-4**: WHEN an update fails midway THE SYSTEM SHALL roll back to the pre-update state via the transaction journal (restored from legacy AC-001, Must)
- **AC-5**: WHEN an update completes THE SYSTEM SHALL run a health check that reports drift such as unindexed archive or unmapped modules (restored from legacy AC-002, Must)
- **AC-6**: WHEN a clean install is checked THE SYSTEM SHALL report zero drift (restored from legacy AC-003, Must)
- **AC-7**: THE SYSTEM SHALL run versioned migrations in order and record which ran (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 187.1**: Register JSON state files with supported versions
- [x] **Task 187.2**: Stamp old files and refuse newer ones
- [x] **Task 187.3**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
| AC-004 | restored | Restored as AC-7 (Should) |
