# DEV-195: Optional external type-safety hook, off by default

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#52](https://github.com/sky2464/Agtoosa/issues/52)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-195.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-195.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa typecheck` runs a configured external checker only when opted in.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Nothing runs unless .agtoosa/typecheck.json enables it.
- **AC-2**: The command is a list, never a shell string.
- **AC-3**: A missing tool is reported as skipped, not as a failure.

- **AC-4**: WHILE the hook is off THE SYSTEM SHALL make no network calls (test) (restored from legacy AC-001, Must)
- **AC-5**: THE SYSTEM SHALL never let hook output override a gate result (restored from legacy AC-002, Must)
- **AC-6**: WHEN enterprise mode is set THE SYSTEM SHALL force the hook off (restored from legacy AC-003, Must)
- **AC-7**: THE SYSTEM SHALL read the service key from the environment only (restored from legacy AC-004, Must)

## 3. Tasks

- [x] **Task 195.1**: Config and runner
- [x] **Task 195.2**: Command
- [x] **Task 195.3**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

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
| AC-004 | restored | Restored as AC-7 (Must) |
