# DEV-196: Keep-awake helper for long agent runs

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#53](https://github.com/sky2464/Agtoosa/issues/53)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-196.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-196.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa keep-awake -- <cmd>` keeps the machine awake while the command runs, where the platform supports it.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: On macOS and Linux with a working inhibitor the command is wrapped; elsewhere it runs unchanged with a notice.
- **AC-2**: The helper is optional and never required by another command.
- **AC-3**: The wrapped command's exit code is returned.

- **AC-4**: WHEN `--awake on` runs on macOS THE SYSTEM SHALL start `caffeinate` tied to the session and `status` SHALL report it (restored from legacy AC-001, Must)
- **AC-5**: WHEN the session ends or `--awake off` runs THE SYSTEM SHALL stop the helper (restored from legacy AC-002, Must)
- **AC-6**: WHEN run on a non-macOS host THE SYSTEM SHALL report that it is a no-op (restored from legacy AC-003, Must)

## 3. Tasks

- [x] **Task 196.1**: Build the platform wrapper with a usability probe
- [x] **Task 196.2**: Add the command
- [x] **Task 196.3**: Tests — _Requirements: AC-4, AC-5, AC-6_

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
