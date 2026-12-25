# DEV-318: Slash commands installed for every AI tool in the project

> **Cycle:** DEV-318  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Rules files (AGENTS.md, CLAUDE.md, .cursor/rules, .windsurfrules, Copilot instructions) and skills (.agents, .claude, .opencode) were already installed; only OpenCode got slash-command files.
- Claude Code already lists .claude/skills as slash commands, so .claude/commands would duplicate them.
- The Perplexity CLI does not read project slash commands; it uses .agents/skills and `//` to send a slash.

### Asked and answered

- **Assumptions accepted by the person:** "agtoosa should install slash commands and skills and rules and everything locally on the project folders so any agentic ai solutions should be able to use it" — then "yes, ag-spec it" after reviewing the built change and its assumptions.

---

## 1. Goal Contract

- Outcome: Onboarding writes Agtoosa's skills, rules and slash commands into the project folder so Cursor, Copilot, Windsurf, Gemini CLI, OpenCode, Claude Code and Codex can all run /ag-* commands with no global setup.
- Success proof: python -m pytest tests/test_workflow_skills.py -q passes, including a test that installs into an empty folder and finds a command for every workflow in each tool's folder.

## 2. Acceptance Criteria

- **AC-1**: agtoosa skill install --workflows and agtoosa onboard write one command per workflow to .opencode/commands, .cursor/commands, .github/prompts (*.prompt.md), .windsurf/workflows and .gemini/commands (*.toml).
- **AC-2**: Gemini commands are valid TOML with a description and a prompt that passes the user's arguments through (the Gemini args placeholder).
- **AC-3**: No .claude/commands folder is written; Claude Code reads the same workflows from .claude/skills, so commands are not listed twice.
- **AC-4**: A command file without the agtoosa-managed-command marker is never overwritten and is reported in skipped_user_files.
- **AC-5**: -t cursor, windsurf, copilot or gemini installs commands for that tool only; outside the Agtoosa repo the internal agi commands are removed from every command folder.

## 3. Tasks

- [x] **Task 1.1**: Add COMMAND_HOSTS and a TOML renderer in agtoosa/workflow/workflow_skills.py and install commands for every host (AC-1, AC-2, AC-3, AC-4, AC-5)
- [x] **Task 1.2**: Pass the cursor, windsurf, copilot and gemini targets through in agtoosa/workflow/onboard.py and agtoosa/cli/lifecycle_cmd.py (AC-5)
- [x] **Task 1.3**: Tests in tests/test_workflow_skills.py for every command folder, the TOML format and a user-written command (AC-1, AC-2, AC-3, AC-4). Covered by test_install_writes_slash_commands_for_every_agent_host, test_install_keeps_user_written_command and test_single_target_installs_only_that_tools_commands

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph was built by a different parser version or configuration. Run `agtoosa graph build`.

- `agtoosa/workflow/workflow_skills.py`: `install_workflows`, `render_command`, `_remove_internal`
  - Called by: `cmd_tracker` in `agtoosa/cli/delivery_cmds.py`, `cmd_skill_install` in `agtoosa/cli/graph_cmd.py`, `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py` and 1 more
  - Tests: `test_ag_next_installs_and_routes_its_aliases` in `tests/test_ag_next_skill.py`, `test_ag_status_installs_and_routes` in `tests/test_ag_status_skill.py`, `test_internal_skills_are_installed_only_in_the_agtoosa_repo` in `tests/test_existing_project.py` and 12 more
- `agtoosa/workflow/onboard.py`: `write_mcp_config`, `detect_dispatch_tools`, `write_dispatch_preset`
  - Called by: `cmd_onboard` in `agtoosa/cli/onboard_cmd.py`, `cmd_scan` in `agtoosa/cli/scan_cmd.py`, `check_dispatch` in `agtoosa/workflow/doctor.py`
  - Tests: `test_mcp_config_refuses_to_clobber_invalid_or_unrelated_json` in `tests/test_onboard.py`, `test_onboard_offers_detected_dispatch_presets_and_writes_only_after_accept` in `tests/test_onboard.py`, `test_dispatch_preset_refuses_flags_that_turn_permission_checks_off` in `tests/test_onboard.py`
- `agtoosa/cli/lifecycle_cmd.py`: `_report_github_verdict`, `cmd_benchmark_run`, `cmd_agent_init`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cli_ci_benchmark_and_run` in `tests/test_benchmark.py`, `promote` in `tests/test_instructions_memory.py`, `test_cmd_agent_init_53` in `tests/test_verified_cli_a.py`
- `agtoosa/core/agent_rules.py`: `install_claude_md`, `retire_old_rules`, `install_all`
  - Called by: `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py`, `_handle_post` in `agtoosa/graph/server.py`, `install` in `agtoosa/workflow/adapters.py` and 1 more
  - Tests: `test_fresh_installation_all_targets` in `tests/test_agent_rules.py`, `test_non_destructive_preservation_of_existing_instructions` in `tests/test_agent_rules.py`, `test_old_managed_rules_are_replaced_and_user_text_is_kept` in `tests/test_existing_project.py` and 5 more
- `agtoosa/workflow/hook_guard.py`: `_claude_folder`, `install_claude_hooks`, `claude_hooks_installed`
  - Called by: `cmd_hook` in `agtoosa/cli/hook_cmd.py`, `cmd_review_promote` in `agtoosa/cli/lifecycle_cmd.py`, `cmd_agent_init` in `agtoosa/cli/lifecycle_cmd.py` and 2 more
  - Tests: `test_install_merges_and_is_idempotent` in `tests/test_hook_guard.py`, `test_uninstall_leaves_other_hooks` in `tests/test_hook_guard.py`, `test_unparseable_settings_are_never_overwritten` in `tests/test_hook_guard.py` and 1 more

## Approval

- 2026-12-25: approved by Navid (spec 1513eb29cb53), recorded by an agent

## Evidence

- 2026-12-25 Task 1.1: `python -m pytest tests/test_workflow_skills.py -q` passed (exit 0)
- 2026-12-25 Task 1.2: `python -m pytest tests/test_workflow_skills.py -q` passed (exit 0)
- 2026-12-25 Task 1.3: `python -m pytest tests/test_workflow_skills.py -q` passed (exit 0)
