# DEV-298: Guard allows Claude memory and scratch writes

> **Cycle:** DEV-298  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

The PreToolUse guard installed by onboarding denies every Write or Edit outside the workspace with `path_outside_workspace`. Claude Code keeps its memory notes and scratch files outside the repo, so on this repo it could no longer save either. Shell commands are not path-checked, so a redirect still writes there.

Found while dogfooding the install on 2026-12-23.

---

## 1. Goal Contract

- Outcome: Claude can save its memory notes and scratch files while the guard still blocks other writes outside the repo
- Success proof: tests/test_hook_guard.py shows the two folders allowed and every other outside path denied

## 2. Acceptance Criteria

- **AC-1**: A Write or Edit inside this workspace's Claude memory folder is allowed
- **AC-2**: A Write or Edit inside the Claude session scratch folder is allowed
- **AC-3**: Other outside paths stay denied, including other projects' memory folders, ~/.claude settings, and symlinks or .. paths that escape an allowed folder
- **AC-4**: Sensitive file names and secret content stay blocked in the allowed folders
- **AC-5**: The docs state that shell redirects are not path-checked by the guard

## 3. Tasks

- [x] **Task 1.1**: Add the two allowed roots in _check_write in agtoosa/workflow/hook_guard.py, resolved and limited to this workspace
- [x] **Task 1.2**: Add allow and deny tests to tests/test_hook_guard.py
- [x] **Task 1.3**: Document the allowed folders and the shell limit in docs/power-users.md

## 4. Dependencies

- None recorded.

## 5. Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Memory folder | Tampering: a planted note steers a later session | Only this workspace's memory folder is allowed; secret and sensitive-name checks still apply |
| Scratch folder | Elevation: a symlink or `..` path escapes the folder | Paths are resolved before the folder check |

Denials keep the existing reason codes and record no file content.

## Approval

- 2026-12-23: approved by Navid (spec 82c93b56caff)
