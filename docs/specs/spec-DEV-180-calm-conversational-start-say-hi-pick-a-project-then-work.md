# DEV-180: Calm conversational start — say hi, pick a project, then work

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#37](https://github.com/sky2464/Agtoosa/issues/37)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-180.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-180.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa hello [--pick NAME]` greets, offers known projects and gives at most two next steps without scanning or building anything.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The start is light: no graph build and no file scan.
- **AC-2**: At most two next steps and at most one question.
- **AC-3**: An unknown project name lists the known ones and asks which to work on.

- **AC-4**: WHEN a session starts with a greeting or bare `/agtoosa` THE SYSTEM SHALL show the welcome once and not repeat it later in the session (restored from legacy AC-001, Must)
- **AC-5**: WHILE no project is picked THE SYSTEM SHALL not read project files beyond the project list (restored from legacy AC-002, Must)
- **AC-6**: THE SYSTEM SHALL record prompts-to-build-ready-spec for the first-15 scenario before and after, and the after count SHALL be lower (restored from legacy AC-003, Must)
- **AC-7**: WHEN the welcome shows THE SYSTEM SHALL report update status honestly (current, available, or unknown-offline) (restored from legacy AC-004, Should)
- **AC-8**: THE SYSTEM SHALL ask only blocking questions before building and state defaults for the rest (restored from legacy AC-005, Should)

## 3. Tasks

- [x] **Task 180.1**: Project registry
- [x] **Task 180.2**: Greeting by experience level
- [x] **Task 180.3**: Command
- [x] **Task 180.4**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7, AC-8_

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/workflow-tools.md. Tests: tests/test_flow.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
| AC-004 | restored | Restored as AC-7 (Should) |
| AC-005 | restored | Restored as AC-8 (Should) |
