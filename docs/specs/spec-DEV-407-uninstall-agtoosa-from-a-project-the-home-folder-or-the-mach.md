# DEV-407: Uninstall AgToosa from a project, the home folder or the machine

> **Cycle:** DEV-407  
> **Status:** Build-ready  
> **Target version:** 0.1.6  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- `agtoosa uninstall` exists (`cmd_uninstall` in `agtoosa/cli/setup_cmds.py`, parser in `agtoosa/cli/commands/workspace.py`). Today it defaults to the home folder (`global_install.uninstall`) and `--project` strips only the managed blocks in the repo (`adapters.uninstall`).
- `agtoosa offboard` (`agtoosa/workflow/offboard.py`, `agtoosa/cli/offboard_cmd.py`) already lists, confirms, backs up to `~/.agtoosa/removed` and removes a project's skills, hooks, MCP server and state.
- `other_copies._removal_command` already works out the right uninstall command per install method (brew, uv tool, pipx, `.agtoosa/venv`, pip, bare file).
- Nothing removes the tool itself, and plain `uninstall` never mentions offboard unless you pass `--project`.

### Asked and answered

- **Q1**: How far should `agtoosa uninstall` go? — **Answer:** only on the project folder by default; anything else must be asked for with extra, forcing options.
- **Q2**: How should the wider removals work? — **Answer:** option 1: combinable flags `--global`, `--tool`, `--all`, plus `--yes` and `--dry-run`; `--tool` runs the matching uninstall command last, after confirming.

### Assumptions

- Flipping the default from home to project is a breaking change for scripts; `--project` stays accepted as a no-op with a one-line note, and `--home`/`--platform` keep working with `--global`.
- `--tool` runs only brew, uv tool or pipx uninstall commands. For any other install (pip, bare file, `.agtoosa/venv`) and on Windows, where the running program is locked, it prints the command instead of running it. It never runs `rm`.
- The `--global` backup goes into the same backup folder as the project backup.
- Outside a project, plain `uninstall` says there is nothing to remove there and names the flags; it does not fall back to the home folder.

## 1. Goal Contract

- Outcome: agtoosa uninstall removes the project setup by default, and the global setup and the tool itself only when asked with a flag
- Success proof: `python -m pytest tests/test_uninstall.py -q` passes, covering default, each flag, dry run, refusal without a terminal, and the failure paths.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa uninstall` with no flags does exactly what `agtoosa offboard` does in the current project (same listing, prompt, backup and result) and never touches the home folder or the tool.
- **AC-2**: `--global` also removes the managed blocks under the home folder (`--home` respected), after a backup of each changed file, and lists them in the same preview.
- **AC-3**: `--tool` adds the matching uninstall command as the last step. It runs it only for brew, uv tool or pipx, after every other step has succeeded, and otherwise prints it. A failing command exits non-zero and says the project and global steps already finished.
- **AC-4**: `agtoosa uninstall --all` shows the same preview and removes the same things as `agtoosa uninstall --global --tool`, and `--tool --global` gives the same result as `--global --tool`.
- **AC-5**: One preview lists every step before anything changes; `--dry-run` prints it and exits 0 with no change; without `--yes` and without a terminal, nothing is removed and the exit code is 0 with the `--yes` hint, matching offboard.
- **AC-6**: `--project` is accepted and prints that it is now the default; `--json` returns the plan and result for every step.
- **AC-7**: `agtoosa uninstall --help` shows that the default is the current project and lists `--global`, `--tool` and `--all`; the README install section shows the same commands.

## 3. Tasks

- [x] **Task 1.1**: Do: add `agtoosa/workflow/uninstall.py` with `plan(root, home, scope)` returning the project survey, the home files with managed blocks and the tool command, and `run(plan, backup)` that runs them in order project, global, tool; expose `removal_command` and a `runnable` check in `agtoosa/workflow/other_copies.py`, and a read-only `managed_files(home)` in `agtoosa/workflow/global_install.py`. Change only: `agtoosa/workflow/uninstall.py`, `agtoosa/workflow/other_copies.py`, `agtoosa/workflow/global_install.py`, `tests/test_uninstall.py`. Leave alone: `agtoosa/workflow/offboard.py` behavior. Test: temp project and temp home; tool runner stubbed. Done when: `python -m pytest tests/test_uninstall.py -q`. (AC-1, AC-2, AC-3, AC-4)
- [x] **Task 1.2**: Do: rewrite `cmd_uninstall` to use the plan with one preview and prompt, add `--global`, `--tool`, `--all`, `--yes`, `--dry-run`, `--json`, `--backup-dir` and keep `--project`, `--home`, `--platform`. Change only: `agtoosa/cli/setup_cmds.py`, `agtoosa/cli/commands/workspace.py`, `tests/test_uninstall.py`, `tests/test_setup.py`, `tests/test_install_platforms.py`. Leave alone: `agtoosa/cli/offboard_cmd.py`. Test: CLI runs without a terminal, with `--dry-run`, `--yes`, `--json`. Done when: `python -m pytest tests/test_uninstall.py tests/test_setup.py tests/test_install_platforms.py -q`. (AC-1, AC-5, AC-6)
- [x] **Task 1.3**: Do: update the `uninstall` and `offboard` help and the README install section with the new default and flags. Change only: `agtoosa/cli/commands/workspace.py`, `README.md`, `tests/test_uninstall.py`. Test: help text assertion. Done when: `python -m pytest tests/test_uninstall.py -q`. (AC-7)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/cli/setup_cmds.py`: `cmd_uninstall`, `cmd_global`, `cmd_install`
  - Called by: nothing outside this file
  - Tests: `test_cmd_global_41` in `tests/test_verified_cli_a.py`
- `agtoosa/workflow/global_install.py`: `uninstall`, `install_project`
  - Called by: `cmd_install` in `agtoosa/cli/setup_cmds.py`
  - Tests: `test_global_install_touches_only_home_and_removes_cleanly` in `tests/test_setup.py`
- `agtoosa/workflow/hook_guard.py`: `uninstall_claude_hooks`, `_scratch_folders`, `_memory_project`
  - Called by: `cmd_hook` in `agtoosa/cli/hook_cmd.py`
  - Tests: `test_uninstall_leaves_other_hooks` in `tests/test_hook_guard.py`
- `agtoosa/workflow/adapters.py`: `uninstall`
  - Called by: nothing outside this file
  - Tests: `test_ac1_project_install_idempotent_and_uninstall` in `tests/test_install_platforms.py`, `test_ac1_uninstall_keeps_user_text` in `tests/test_install_platforms.py`
- `agtoosa/workflow/onboard.py`: `unsafe_flags`, `_default_test_command`, `detect_dispatch_tools`
  - Called by: `check_dispatch` in `agtoosa/workflow/doctor.py`
  - Tests: `test_onboard_offers_detected_dispatch_presets_and_writes_only_after_accept` in `tests/test_onboard.py`, `test_dispatch_preset_refuses_flags_that_turn_permission_checks_off` in `tests/test_onboard.py`

## Approval

- 2027-01-01: approved by Navid (spec 161328d5741f), recorded by an agent

## Evidence

- 2027-01-01 Task 1.3: `python -m pytest tests/test_uninstall.py tests/test_setup.py tests/test_install_platforms.py tests/test_offboard.py -q` passed (exit 0)
