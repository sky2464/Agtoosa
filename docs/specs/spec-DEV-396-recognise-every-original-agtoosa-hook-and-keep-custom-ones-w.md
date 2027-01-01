# DEV-396: Recognise every original AgToosa hook and keep custom ones without blocking migration

> **Cycle:** DEV-396  
> **Status:** Build-ready  
> **Target version:** 0.1.2  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- On a clone of DreamToosa all four commands in `.claude/settings.json` are byte-identical to the `3f0ea7a` template, yet `agtoosa/workflow/hook_repair.py` knows one hash and labels the other three custom.
- One retained hook makes `_plan` in `agtoosa/workflow/legacy_migrate.py` raise, so the folder rename is blocked too.
- `.codex/hooks.json` in the same project holds Codex versions of these hooks. Nothing inspects that file. One command contains a machine-specific path.

### Asked and answered

- **Q1**: Should migration still convert criterion IDs by default? **Answer:** Opt-in conversion, keep existing IDs by default.
- **Q2**: What should `--convert-ids` change outside specs and tests? **Answer:** A: update docs and tests, including the changelog and other Markdown, and list source references without editing them.

### Assumptions

- The three reminder hooks are removed on an exact match alone, because they block nothing. The Git blocker still needs its known script and an active guard.
- A malformed settings file is left alone and reported; it does not stop the other repairs.
- This replaces the part of DEV-394 AC-2 that let a custom hook block automatic repair.

## 1. Goal Contract

- Outcome: A project with the original AgToosa hooks migrates without opt-outs, and a custom hook never stops the other repairs.
- Success proof: Preview, apply, repeat and revert a temporary project with all four original hooks, then the same project with one edited hook, comparing bytes each time.

## 2. Acceptance Criteria

- **AC-1**: The Stop, commit-reminder and Write-size hooks are removed when event, matcher, command hash and entry keys all equal the `3f0ea7a` template. The Git blocker is removed only when its command and script hashes match and the Agtoosa Bash guard is active; otherwise it is kept and reported as needing the guard.
- **AC-2**: A custom, edited or unreadable hook entry is kept byte for byte and reported with its event, position and reason. It never prevents verified hook removals, folder renames or link edits in the same run. Unrelated settings and their order survive.
- **AC-3**: `agtoosa doctor` and the migration preview report old AgToosa hooks found in `.codex/hooks.json` by event and position. No command edits that file.
- **AC-4**: `legacy_migrate.report()` returns `operations` and `kept`, and text and JSON previews show both. Applying with kept hooks exits 0, a second apply reports nothing to do and creates no backup, and revert restores the settings bytes.

## 3. Tasks

- [x] **Task 1.1**: Do: Store the four template identities and classify each hook on its own, returning removals and kept entries separately. Add a read-only check of Codex hooks. Change only: `agtoosa/workflow/hook_repair.py`, `agtoosa/workflow/project_layout.py`, `tests/test_hook_repair.py`. Leave alone: the active guard in `hook_guard` and every custom command. Test: all four originals, one edited command, a changed matcher, an extra key, a missing guard, malformed JSON and a Codex file. Done when: `python -m pytest -q tests/test_hook_repair.py` passes. Criteria: AC-1, AC-2, AC-3.
- [x] **Task 2.1**: Do: Stop raising on kept hooks, add `report()` and show kept entries in the preview and after apply. Change only: `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/platform_cmds.py`, `tests/test_repair_migration.py`. Leave alone: the journal, backup and revert format. Test: a custom hook together with a folder rename through preview, apply, repeat and revert. Done when: `python -m pytest -q tests/test_repair_migration.py` passes. Criteria: AC-2, AC-4.
- [x] **Task 3.1**: Do: Report Claude and Codex hooks in doctor with the action each one needs. Change only: `agtoosa/workflow/doctor.py`, `tests/test_repair_diagnostics.py`, `README.md`. Leave alone: project files; doctor stays read-only. Test: original, custom, Codex and malformed settings. Done when: `python -m pytest -q tests/test_repair_diagnostics.py` passes. Criteria: AC-3.

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Project files | Spoofing, tampering | Match hooks by full hash and position, and reject linked settings files. |
| Migration record | Repudiation, information disclosure | Log operation IDs, paths and line numbers. Never print file contents, hook bodies or secrets. |
| Execution | Denial of service, elevation of privilege | Bound file sizes and Git calls. Never run commands or scripts found in the project. |

## 4. Dependencies

- None. Build first: the other 0.1.2 stories use `report()`.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph was built by a different parser version or configuration. Run `agtoosa graph build`.

- `agtoosa/workflow/legacy_migrate.py`: `list_migrations`
  - Called by: `cmd_migrate` in `agtoosa/cli/platform_cmds.py`
  - Tests: `test_repeated_mixed_tree` in `tests/test_migration_repeat.py`, `test_cli_revert` in `tests/test_migration_repeat.py`, `test_stale_and_failure` in `tests/test_migration_transaction.py` and 1 more
- `agtoosa/cli/onboard_cmd.py`: `want_blocking_hooks`
  - Called by: `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py`
  - Tests: none found
- `agtoosa/watcher/hooks.py`: `new_blocking_hooks`, `install_git_hooks`, `remove_git_hooks`
  - Called by: `cmd_graph_hooks` in `agtoosa/cli/graph_cmd.py`, `cmd_guard` in `agtoosa/cli/guard_cmd.py`, `_install_parts` in `agtoosa/cli/lifecycle_cmd.py` and 4 more
  - Tests: `test_generated_git_hooks_parse_when_sh_is_available` in `tests/test_hook_guard.py`, `test_existing_hook_is_not_overwritten` in `tests/test_hook_preservation.py`, `test_our_own_hook_is_refreshed` in `tests/test_hook_preservation.py` and 3 more
- `agtoosa/workflow/hook_guard.py`: `without_our_hooks`, `install_claude_hooks`, `_memory_project`
  - Called by: `cmd_hook` in `agtoosa/cli/hook_cmd.py`, `cmd_review_promote` in `agtoosa/cli/lifecycle_cmd.py`, `_install_parts` in `agtoosa/cli/lifecycle_cmd.py` and 2 more
  - Tests: `test_hook_entrypoint_works_without_sh` in `tests/test_hook_guard.py`, `test_install_merges_and_is_idempotent` in `tests/test_hook_guard.py`, `test_uninstall_leaves_other_hooks` in `tests/test_hook_guard.py` and 3 more
- `agtoosa/graph/migration.py`: `migrate_preserving_manual`, `backup_database`, `export_manual`
  - Called by: nothing outside this file
  - Tests: `test_migration_makes_backup_first_and_carries_only_manual_state` in `tests/test_manual_preservation.py`, `test_migration_refuses_same_file_and_missing_backup_leaves_old_untouched` in `tests/test_manual_preservation.py`, `test_migration_backup_export_import` in `tests/test_verified_support.py`

## Approval

- 2026-12-31: approved by Navid (spec 577494ce560d), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_hook_repair.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_repair_migration.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_repair_diagnostics.py` passed (exit 0)
