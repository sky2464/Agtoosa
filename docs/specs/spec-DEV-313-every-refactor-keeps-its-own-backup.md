# DEV-313: Every refactor keeps its own backup

> **Cycle:** DEV-313  
> **Status:** Build-ready  
> **Type:** story

---

## 1. Goal Contract

- Outcome: Each applied refactor has its own backup that no later refactor can overwrite, so any of them can be rolled back to the files it started from.
- Success proof: `tests/test_refactor_engine.py` passes, including the same prune applied twice, where rolling back both in reverse order restores the original file byte for byte.

## 2. Acceptance Criteria

- **AC-1**: Applying two plans with the same plan id, from Studio or the command line, creates two backups with different backup ids, and the first backup's files and manifest are unchanged by the second apply.
- **AC-2**: Rolling back the second and then the first restores the original file byte for byte.
- **AC-3**: The `backup_id` returned by `apply_plan` is the id that `agtoosa refactor rollback`, Studio and the PR repair agent use, and it stays a safe folder name. The automatic rollback after a failed check restores that same backup.
- **AC-4**: Backups made before this change are still listed and can still be rolled back by their old id.
- **AC-5**: `agtoosa refactor backups` and the Studio backup list show the newest first by creation time, with the id to use for rollback.
- **AC-6**: `agtoosa refactor rollback` without an id changes nothing, exits 1, and prints the existing backups newest first with the full command for each, or says there are none.

## Decisions

- **A new id per apply, not a refusal.** Pruning again after a rollback is normal use and must keep working.
- **Rollback without an id lists and does not guess.** Restoring the latest backup by default could undo the wrong change.
- **Not in scope:** deleting old backups, and refusing a rollback when the file was edited after the refactor.

## 3. Tasks

- [x] **Task 1.1**: Give each apply its own backup. **Do:** in `apply_plan()`, set the backup id to `<plan_id>_<UTC time as YYYYMMDDTHHMMSS plus microseconds>` and create its folder with `exist_ok=False`; if it exists, add `_2`, `_3` and so on. Write `backup_id` into the manifest beside `plan_id`. Use the new id in every returned `backup_id` and in both automatic rollbacks. **Change only:** `agtoosa/refactor/engine.py`, `tests/test_refactor_engine.py`, `tests/test_studio_server.py`. **Leave alone:** the folder `.agtoosa/refactor_backups/`, the manifest's existing fields and the `rollback()` path checks. Two existing assertions compare a backup's `plan_id` with `backup_id`; change them to compare `backup_id`. **Test:** apply the same plan id twice with a fixed clock and roll both back in reverse order to the original bytes; trigger the automatic rollback after a syntax error; roll back a hand-made folder in the old format. **Done when:** `python -m pytest tests/test_refactor_engine.py tests/test_studio_server.py tests/test_studio_security.py -q` passes. (AC-1, AC-2, AC-3, AC-4)
- [x] **Task 1.2**: List the newest backup first. **Do:** in `list_backups()`, sort by `created_at`, newest first, then by folder name; entries without a time go last. Set `backup_id` on every entry to its folder name, so old backups have one too. In `cmd_refactor_backups()`, print `backup_id` instead of `plan_id`. **Change only:** `agtoosa/refactor/engine.py`, `agtoosa/cli/refactor_cmd.py`, `tests/test_refactor_engine.py`. **Leave alone:** Studio's backup list, which shows this list as it is. **Test:** three backups whose names sort differently from their times, one of them in the old format, come back in time order with the right ids. **Done when:** `python -m pytest tests/test_refactor_engine.py tests/test_verified_cli_b.py -q` passes. (AC-5)
- [x] **Task 1.3**: Help when the id is missing. **Do:** in the `refactor rollback` shortcut in `main()`, when no id follows, print each backup newest first as a full `agtoosa refactor rollback <backup_id>` command, or say there are none, and return 1. Read `-C` before listing, so the right project is used. Restore nothing. **Change only:** `agtoosa/cli/main.py`, `tests/test_refactor_engine.py`. **Leave alone:** rollback with an id. Import only the refactor engine on this path, because it must work when other modules are broken. **Test:** with two backups, with none, and with `-C <folder>`; check the exit code, the order and that no file changed. **Done when:** `python -m pytest tests/test_refactor_engine.py tests/test_verified_cli_c.py -q` passes. (AC-6)
- [x] **Task 1.4**: Correct the rule given to assistants. **Do:** in the Emergency Rollback rule, replace the command without an id with two lines: `agtoosa refactor backups`, then `agtoosa refactor rollback <backup_id>`. **Change only:** `agtoosa/core/agent_rules.py`, `tests/test_agent_rules.py`. **Leave alone:** the installed copies in this repository's own rule files, which the owner has uncommitted changes in. **Test:** the generated rules contain both commands and no rollback command without an id. **Done when:** `python -m pytest tests/test_agent_rules.py -q` passes. (AC-6)

## 4. Dependencies

- DEV-312: both stories change `apply_plan` in `agtoosa/refactor/engine.py`, so build that one first.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/refactor/engine.py`: `apply_plan`, `rollback`, `list_backups`
  - Called by: `main` in `agtoosa/cli/main.py`, `cmd_refactor_decouple` in `agtoosa/cli/refactor_cmd.py`, `cmd_refactor_dead_code` in `agtoosa/cli/refactor_cmd.py` and 7 more
  - Tests: `setUp` in `tests/test_refactor_engine.py`, `test_create_dead_code_plan` in `tests/test_refactor_engine.py`, `test_dry_run_diff_generation` in `tests/test_refactor_engine.py` and 5 more
- `agtoosa/cli/refactor_cmd.py`: `cmd_refactor_rollback`, `cmd_refactor_backups`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cmd_refactor_backups_34` in `tests/test_verified_cli_b.py`, `test_refactor_rollback_and_economics` in `tests/test_verified_cli_c.py`
- `agtoosa/core/agent_rules.py`: `retire_old_rules`, `imports_agents`, `install_claude_md`
  - Called by: `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py`, `_handle_post` in `agtoosa/graph/server.py`, `extract_graph_data` in `agtoosa/graph/visualizer.py` and 6 more
  - Tests: `test_fresh_installation_all_targets` in `tests/test_agent_rules.py`, `test_non_destructive_preservation_of_existing_instructions` in `tests/test_agent_rules.py`, `test_old_managed_rules_are_replaced_and_user_text_is_kept` in `tests/test_existing_project.py` and 6 more
- `agtoosa/cli/main.py`
  - Called by: nothing outside this file
  - Tests: `capture_args` in `tests/cli_capture.py`, `make_workspace` in `tests/cli_capture.py`, `test_cli_agent_init_command` in `tests/test_agent_rules.py` and 161 more
- `agtoosa/graph/server.py`: `run_studio_server`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`, `_serve` in `agtoosa/cli/scan_cmd.py`
  - Tests: `test_server_agent_enforce_endpoint` in `tests/test_genesis_onboarding.py`, `test_studio_over_a_scan_is_read_only` in `tests/test_scan.py`, `serve` in `tests/test_studio_api.py` and 8 more

## Evidence

- 2026-12-25 Task 1.1: `python -m pytest -q tests/test_refactor_engine.py tests/test_studio_server.py tests/test_studio_security.py tests/test_verified_cli_c.py tests/test_agent_rules.py` passed (exit 0)
- 2026-12-25 Task 1.2: `python -m pytest -q tests/test_refactor_engine.py tests/test_studio_server.py tests/test_studio_security.py tests/test_verified_cli_c.py tests/test_agent_rules.py` passed (exit 0)
- 2026-12-25 Task 1.3: `python -m pytest -q tests/test_refactor_engine.py tests/test_studio_server.py tests/test_studio_security.py tests/test_verified_cli_c.py tests/test_agent_rules.py` passed (exit 0)
- 2026-12-25 Task 1.4: `python -m pytest -q tests/test_refactor_engine.py tests/test_studio_server.py tests/test_studio_security.py tests/test_verified_cli_c.py tests/test_agent_rules.py` passed (exit 0)
