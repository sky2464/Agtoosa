# DEV-191: Connectors and add-ons load only when needed

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#48](https://github.com/sky2464/Agtoosa/issues/48)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-191.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-191.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa addons <command>` lists the add-ons that would load for a command.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Only add-ons whose triggers name the command (or *) load.
- **AC-2**: An invalid manifest is a clear error.
- **AC-3**: With no manifest nothing loads.

- **AC-4**: THE SYSTEM SHALL keep declared connectors and add-ons unloaded at session start (restored from legacy AC-001, Must)
- **AC-5**: WHEN a workflow needs a connector THE SYSTEM SHALL load only that one (restored from legacy AC-002, Must)
- **AC-6**: THE SYSTEM SHALL keep startup tokens flat as connector count grows (measured with DEV-181 tooling) (restored from legacy AC-003, Must)
- **AC-7**: THE SYSTEM SHALL say in the welcome how many connectors are held back (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 191.1**: Manifest format and resolver
- [x] **Task 191.2**: Command
- [x] **Task 191.3**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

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
