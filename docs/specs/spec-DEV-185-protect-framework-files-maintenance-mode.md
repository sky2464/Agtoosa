# DEV-185: Protect Framework Files — Maintenance Mode

> **Cycle:** DEV-185  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#42](https://github.com/sky2464/Agtoosa/issues/42)

## 1. Goal Contract

- Outcome: files AgToosa manages cannot be edited by an agent unless a person opens a time-limited maintenance window.
- Success proof: the hook guard denies a write to a framework file with `framework_file_protected` until `agtoosa maintenance on` is run by a person.

## 2. Acceptance Criteria

- **AC-1**: Framework files (workflow skills, adapter rule files, hook settings, constitution and routing config) are denied to agent writes by default.
- **AC-2**: Only a person at an interactive terminal can open a window; it has a reason and expires on its own.
- **AC-3**: The window file and the undo journal are protected state agents cannot edit.
- **AC-4**: A damaged window file counts as closed.

- **AC-5**: WHILE maintenance mode is off WHEN an agent edits an AgToosa-owned file in a generated project THE SYSTEM SHALL block the edit and name maintenance mode as the way through (restored from legacy AC-001, Must)
- **AC-6**: WHEN a message starts with `MM:` or the user turns maintenance mode on THE SYSTEM SHALL allow framework edits and show the mode in status (restored from legacy AC-002, Must)
- **AC-7**: THE SYSTEM SHALL expire maintenance mode after a set idle time and never turn it on implicitly (restored from legacy AC-003, Must)
- **AC-8**: THE SYSTEM SHALL enforce the same rule through Claude Code hooks and Cursor hooks (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 1.1**: Window state and framework globs (`agtoosa/security/maintenance.py`)
- [x] **Task 1.2**: Hook guard enforcement and `agtoosa maintenance on|off|status` — _Requirements: AC-5, AC-6, AC-7, AC-8_

> **Note:** Legacy source spec: [docs/archived/spec-DEV-185.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-185.md).

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/framework-safety.md. Tests: tests/test_framework_safety.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-5 (Must) |
| AC-002 | restored | Restored as AC-6 (Must) |
| AC-003 | restored | Restored as AC-7 (Must) |
| AC-004 | restored | Restored as AC-8 (Should) |
