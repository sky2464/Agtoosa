# DEV-397: Keep criterion IDs by default and make conversion an explicit complete choice

> **Cycle:** DEV-397  
> **Status:** Build-ready  
> **Target version:** 0.1.2  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- DreamToosa has two specs with 32 custom IDs each. No ID belongs to both, yet four lines in shared tests stop the conversion as ambiguous, because `_rewrite` looks at every story named in the file instead of the spec that defines the ID.
- Conversion reads only the docs folder and `tests/`. It leaves old IDs in `CHANGELOG.md` and two source files without saying so.
- Native reading of custom IDs shipped in 0.1.1, so conversion is not needed for the workflow.

### Asked and answered

- **Q1**: Should migration still convert criterion IDs by default? **Answer:** Opt-in conversion, keep existing IDs by default.
- **Q2**: What should `--convert-ids` change outside specs and tests? **Answer:** A: update docs and tests, including the changelog and other Markdown, and list source references without editing them.

### Assumptions

- `--keep-legacy-ids` stays accepted and does nothing new. Combining it with `--convert-ids` is an error.
- Projects already converted by 0.1.1 stay converted and their saved mappings keep working.
- A converted reference in a file that names more than one story gains its story ID, so `AC-1` stays traceable.
- This replaces the default chosen in DEV-393 AC-4.

## 1. Goal Contract

- Outcome: Migration leaves existing criterion IDs alone, and `--convert-ids` converts them in all Markdown and tests and lists what remains in source code.
- Success proof: On a temporary project with two specs that use custom IDs and share a test file, compare bytes after a default migration, then after `--convert-ids`, repeat and revert.

## 2. Acceptance Criteria

- **AC-1**: Without `--convert-ids`, `migrate legacy`, `update` and `upgrade` change no criterion ID and write no alias file, while native reading of custom IDs is unchanged. `--keep-legacy-ids` is still accepted, and using it with `--convert-ids` exits nonzero before any write.
- **AC-2**: With `--convert-ids`, a reference resolves to the one spec that defines the ID, whichever other stories the line or file names. An ID defined by two specs is refused unless the line names one of them, and every such line is listed in one message.
- **AC-3**: Conversion covers tracked Markdown in the whole repository, including `CHANGELOG.md`, and files under `tests/`. It skips `legacy`, `archive` and `fixtures` folders and fenced examples. In a file that names several stories each converted reference reads `DEV-n AC-n`, except a spec's references to its own criteria, which stay bare so its tasks and evidence still find them. Shortened lists such as `TRI-A-001, 002` convert in full.
- **AC-4**: The preview and the apply result list each remaining old ID in other tracked source files as path, line and ID, and never edit those files. Revert restores every converted byte, and evidence recorded before conversion stays proven.
- **AC-5**: Aliases written by 0.1.1 keep resolving, and a default run on a project converted by 0.1.1 plans no ID change.

## 3. Tasks

- [x] **Task 1.1**: Do: Resolve each reference by its defining spec, qualify it in files that name several stories, and collect all ambiguous lines before failing. Change only: `agtoosa/workflow/criteria_conversion.py`, `tests/test_criteria_conversion.py`. Leave alone: the shared criteria reader. Test: unique IDs in shared tests, an ID defined twice, fenced text and a repeat run. Done when: `python -m pytest -q tests/test_criteria_conversion.py` passes. Criteria: AC-2, AC-3.
- [x] **Task 2.1**: Do: Extend the scan to tracked Markdown and return leftover source references without editing them. Change only: `agtoosa/workflow/criteria_conversion.py`, `agtoosa/workflow/legacy_migrate.py`, `agtoosa/workflow/project_layout.py`, `agtoosa/core/evidence.py`, `tests/test_criteria_conversion.py`, `tests/test_criteria_migration.py`. Leave alone: source files, archives and fixtures. Test: changelog edits, source leftovers, evidence after conversion, revert and a project converted by 0.1.1. Done when: `python -m pytest -q tests/test_criteria_conversion.py tests/test_criteria_migration.py` passes. Criteria: AC-3, AC-4, AC-5.
- [x] **Task 3.1**: Do: Add `--convert-ids` to migrate, update and upgrade, make keeping IDs the default and document it. Change only: `agtoosa/cli/commands/onboarding.py`, `agtoosa/cli/registry.py`, `agtoosa/cli/main.py`, `agtoosa/cli/platform_cmds.py`, `agtoosa/workflow/self_update.py`, `agtoosa/workflow/legacy_migrate.py`, `README.md`, `tests/test_update_cli.py`, `tests/test_criteria_migration.py`. Leave alone: the other opt-outs. Test: default, opt-in, the old flag and both flags together on each command. Done when: `python -m pytest -q tests/test_update_cli.py tests/test_criteria_migration.py tests/test_ag_shorthand.py` passes. Criteria: AC-1.

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Project files | Spoofing, tampering | Edit only tracked files inside the workspace and refuse linked paths and unclear references. |
| Migration record | Repudiation, information disclosure | Log operation IDs, paths and line numbers. Never print file contents, hook bodies or secrets. |
| Execution | Denial of service, elevation of privilege | Bound file sizes and Git calls. Never run commands or scripts found in the project. |

## 4. Dependencies

- After DEV-396, which adds the shared report.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph was built by a different parser version or configuration. Run `agtoosa graph build`.

- `agtoosa/workflow/legacy_migrate.py`: `list_migrations`
  - Called by: `cmd_migrate` in `agtoosa/cli/platform_cmds.py`
  - Tests: `test_repeated_mixed_tree` in `tests/test_migration_repeat.py`, `test_cli_revert` in `tests/test_migration_repeat.py`, `test_stale_and_failure` in `tests/test_migration_transaction.py` and 1 more
- `docs/evidence/reference_adapter.py`: `convert_reference`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/workflow/plan_io.py`: `convert`
  - Called by: nothing outside this file
  - Tests: `test_unreadable_formats_and_untrusted_input` in `tests/test_plan.py`
- `agtoosa/parser/doc_parser.py`: `MarkdownDocParser`
  - Called by: `cmd_lifecycle_spec` in `agtoosa/cli/lifecycle_cmd.py`, `__init__` in `agtoosa/parser/__init__.py`, `load_stories` in `agtoosa/workflow/next_router.py` and 2 more
  - Tests: `_story` in `tests/test_existing_project_results.py`, `test_markdown_doc_parser` in `tests/test_lifecycle.py`, `test_markdown_doc_references_existing_workspace_files` in `tests/test_parser.py` and 3 more
- `agtoosa/review/ci.py`: `format_markdown`, `spec_drift_markdown`, `widely_used_markdown`
  - Called by: `format_markdown` in `agtoosa/review/pr_bot.py`
  - Tests: `test_format_approved_verdict` in `tests/test_ci_gate.py`, `test_format_blocked_with_drift_alarms` in `tests/test_ci_gate.py`, `test_pr_comment_carries_the_drift_summary` in `tests/test_spec_drift.py`

## Approval

- 2026-12-31: approved by Navid (spec e0ed53d8b55e), recorded by an agent
- 2026-12-31: approved by Navid (spec df36a72c4f8f), recorded by an agent

## Amendments

- 2026-12-31: AC-3: a spec's own references stay bare so tasks and evidence still find them; task 2.1 also changes core/evidence.py and project_layout.py (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_criteria_conversion.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_criteria_conversion.py tests/test_criteria_migration.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_update_cli.py tests/test_criteria_migration.py tests/test_ag_shorthand.py` passed (exit 0)
