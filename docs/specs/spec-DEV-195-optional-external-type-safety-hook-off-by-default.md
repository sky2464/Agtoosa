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

## 3. Tasks

- [x] **Task 195.1**: Config and runner
- [x] **Task 195.2**: Command
- [x] **Task 195.3**: Tests

---

## 5. Delivered

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
| AC-004 | restored | Restored as AC-7 (Must) |
