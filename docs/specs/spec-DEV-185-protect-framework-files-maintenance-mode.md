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

## 3. Tasks

- [ ] **Task 1.1**: Window state and framework globs (`agtoosa/security/maintenance.py`)
- [ ] **Task 1.2**: Hook guard enforcement and `agtoosa maintenance on|off|status`

> Note: the original legacy spec for this story is in a private repository and was not available; these criteria are derived from the story title and the current codebase.

---

## 5. Delivered

Docs: docs/framework-safety.md. Tests: tests/test_framework_safety.py.
