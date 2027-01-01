# DEV-398: Show every migration blocker at once and never let a project block the tool update

> **Cycle:** DEV-398  
> **Status:** Build-ready  
> **Target version:** 0.1.2  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- `agtoosa update` runs the project preflight before it installs. A blocked project therefore cannot receive the release that unblocks it without `--no-migrate`.
- The planner raises on its first problem, so blockers appear one at a time.
- After the folder rename `dreamtoosa/repos.yml` still names `Docs/Master-Plan.md`. That path is read with `git show`, which is case-sensitive on every system, and the 0.1.1 preview says nothing about it.
- 0.1.1 is already released, so its users need `agtoosa update --no-migrate` once.

### Asked and answered

- **Q1**: Should migration still convert criterion IDs by default? **Answer:** Opt-in conversion, keep existing IDs by default.
- **Q2**: What should `--convert-ids` change outside specs and tests? **Answer:** A: update docs and tests, including the changelog and other Markdown, and list source references without editing them.

### Assumptions

- Config and source paths are reported with file and line, never edited.
- `update --check` exits 1 when something blocks the migration and 0 when hooks are only kept or paths only reported.
- When the tool installs but the project is blocked, `update` exits 1, so automation notices.

## 1. Goal Contract

- Outcome: One preview names every blocker and every stale `Docs/` path, and a blocked project can still receive a fixed Agtoosa version.
- Success proof: Run the whole flow on a temporary project shaped like DreamToosa, including an update from a blocked state with a fake release and installer.

## 2. Acceptance Criteria

- **AC-1**: The migration preview and `update --check` list every independent blocker in one run, covering case collisions, unresolved links, occupied destinations and ID conflicts, each with its path and the flag or action that resolves it. `report()` and JSON output gain `blockers` and `references`; existing keys keep their meaning.
- **AC-2**: `update --check` exits 1 with any blocker and 0 when there are only kept hooks or reported references. It writes nothing in either case. Apply with any blocker exits nonzero and changes no file.
- **AC-3**: When a folder rename is planned, the preview lists each tracked text file outside `legacy`, `archive` and `fixtures` that still names the old path, as file, line and old path, and never edits it. Binary files and files over 1 MB are skipped and counted.
- **AC-4**: A blocked project no longer stops a verified tool update: the tool installs, no project file changes, the blockers are printed and the command exits 1. Checksum, `--accept-breaking` and `--confirm` rules are unchanged, and `--confirm` shows the blockers before asking.
- **AC-5**: A project with two custom-ID specs sharing tests, all four original hooks, a Codex hooks file, `Docs/Context/` and a YAML plan path passes preview, apply, repeat and byte-exact revert without opt-outs, and `agtoosa next dry` names its open build task before and after.
- **AC-6**: The README and the 0.1.2 changelog notes tell 0.1.1 users with a blocked project to run `agtoosa update --no-migrate` and then `agtoosa migrate legacy`.

## 3. Tasks

- [x] **Task 1.1**: Do: Collect blockers from each planner instead of raising on the first, and refuse apply while any remain. Change only: `agtoosa/workflow/legacy_migrate.py`, `agtoosa/workflow/case_repair.py`, `agtoosa/cli/platform_cmds.py`, `tests/test_migration_report.py`, `tests/test_case_repair.py`. Leave alone: the journal and revert code. Test: three blockers together, each alone, JSON keys and a refused apply that changes nothing. Done when: `python -m pytest -q tests/test_migration_report.py tests/test_case_repair.py tests/test_platform_tools.py` passes. Criteria: AC-1, AC-2.
- [x] **Task 2.1**: Do: List tracked text that still names a renamed folder. Change only: `agtoosa/workflow/case_repair.py`, `agtoosa/workflow/legacy_migrate.py`, `agtoosa/workflow/doctor.py`, `tests/test_case_repair.py`. Leave alone: the reported files. Test: YAML, Python and JSON paths, binary and large files, and excluded folders. Done when: `python -m pytest -q tests/test_case_repair.py` passes. Criteria: AC-3.
- [x] **Task 3.1**: Do: Install a verified release when the project is blocked, skip its migration and report both results. Change only: `agtoosa/workflow/self_update.py`, `agtoosa/workflow/update_project.py`, `tests/test_update_project.py`, `tests/test_update_check.py`. Leave alone: checksum, breaking-version and source-checkout rules. Test: a blocked project with a newer, current, breaking and unverified release, plus check exit codes. Done when: `python -m pytest -q tests/test_update_project.py tests/test_update_check.py tests/test_update_cli.py` passes. Criteria: AC-2, AC-4.
- [x] **Task 4.1**: Do: Add the DreamToosa-shaped release test and document the upgrade from 0.1.1. Change only: `tests/test_migration_release.py`, `README.md`, `CHANGELOG.md`. Leave alone: real projects; build the fixture in a temporary folder. Test: the whole flow in one test, on case-sensitive and case-insensitive file systems. Done when: `python -m pytest -q tests/test_migration_release.py` passes. Criteria: AC-5, AC-6.

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Project files | Spoofing, tampering | Report untrusted paths as plain text and keep release checksum verification ahead of every install. |
| Migration record | Repudiation, information disclosure | Log operation IDs, paths and line numbers. Never print file contents, hook bodies or secrets. |
| Execution | Denial of service, elevation of privilege | Bound file sizes and Git calls. Never run commands or scripts found in the project. |

## 4. Dependencies

- After DEV-396 and DEV-397. The release test covers all three stories.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph was built by a different parser version or configuration. Run `agtoosa graph build`.

- `agtoosa/workflow/update_project.py`: `preview`, `apply_checked`, `consent`
  - Called by: `run` in `agtoosa/workflow/self_update.py`
  - Tests: `test_installed_handoff_and_flags` in `tests/test_update_cli.py`, `run` in `tests/test_update_cli.py`, `test_installed_refusal_keeps_original` in `tests/test_update_cli.py` and 1 more
- `agtoosa/observability/causal.py`: `_is_path_blocked_by_z`
  - Called by: nothing outside this file
  - Tests: `test_causal_engine_backdoor_and_adjustment` in `tests/test_verified_observability.py`
- `agtoosa/workflow/checkpoints.py`: `blockers`, `_path`
  - Called by: `readiness` in `agtoosa/workflow/ship_phase.py`
  - Tests: `test_checkpoint_blocks_ship_until_confirmed_and_names_verifier_and_commit` in `tests/test_flow.py`, `test_confirmation_needs_a_person_and_specs_without_checkpoints_are_unaffected` in `tests/test_flow.py`, `test_checkpoints_phases_and_records` in `tests/test_verified_workflow_a.py`
- `agtoosa/benchmark/claims.py`: `_doc_paths`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/project_manager.py`: `ledger_entry`, `run_action`, `ProjectManagerError`
  - Called by: `_act` in `agtoosa/cli/plan_cmds.py`
  - Tests: `test_gated_actions_become_decision_cards_and_are_never_run` in `tests/test_project_manager.py`, `test_drafts_are_written_to_files_and_unknown_actions_are_refused` in `tests/test_project_manager.py`, `test_usage_limit_breaker_and_change_cap_stop_all_writes` in `tests/test_project_manager.py`

## Approval

- 2026-12-31: approved by Navid (spec bbfd2fb12220), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_migration_report.py tests/test_case_repair.py tests/test_platform_tools.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_case_repair.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_update_project.py tests/test_update_check.py tests/test_update_cli.py` passed (exit 0)
- 2026-12-31 Task 4.1: `python -m pytest -q tests/test_migration_release.py` passed (exit 0)
