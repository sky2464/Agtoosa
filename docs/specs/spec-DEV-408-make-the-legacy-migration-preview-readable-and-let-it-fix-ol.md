# DEV-408: Make the legacy migration preview readable and let it fix old paths

> **Cycle:** DEV-408  
> **Status:** Build-ready  
> **Target version:** 0.1.6  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- `update_project.summary` and the `migrate legacy` preview in `agtoosa/cli/platform_cmds.py` print `op.get('src','')`, so every modify or create line reads `modify:  -> FILE`.
- Under `update --no-migrate`, `agtoosa/workflow/self_update.py` prints "Project migration skipped." and then "Pending project operations: 0", which reads as "nothing to migrate" when nothing was checked. "Installed: X; latest: Y" and "Nothing to install: you have X, and the newest release is Y" say the same thing twice.
- `case_repair.references` is documented as "Nothing here is ever edited". It matches only the spelling each case pair starts from, so `Docs/Context/...` is never matched against the nested pair `docs/Context -> docs/context`. A line naming both spellings (a fallback, e.g. `agtoosa-verify.sh:425`) is reported once per spelling.
- Lines such as `Docs/tools/agtoosa-verify.sh:13 Docs/agtoosa-verify.sh` already point to a file that is not there, so a plain folder swap would keep them wrong.
- `hook_repair.codex` only reports old hooks in `.codex/hooks.json` ("remove it by hand"), while `hook_repair.inspect` rewrites `.claude/settings.json`.
- `case_repair.rename` already does the two-step `git mv` through a temporary name, so macOS case renames work; the preview does not say so.
- Historical files (`reports/**`, past `CHANGELOG.md` entries) are listed as references to change, which they should not be.

### Asked and answered

- **Q1**: Should `migrate legacy --apply` rewrite old-path references itself? — **Answer:** option 1: an opt-in `--rewrite-refs` that rewrites code, config and tests, skips history, still only lists documents, and is covered by the backup and `migrate revert`.
- **Q2**: What should `--rewrite-refs` do with a reference whose old target does not exist? — **Answer:** option 1 (the person said "yes to all"): rewrite it only when exactly one tracked file has that name; otherwise leave it and list it as already broken.

### Assumptions

- **Assumptions accepted by the person:** "yes to all", covering the assumptions below.
- History means `reports/**`, `docs/archive/**`, `docs/legacy/**` and every `CHANGELOG.md` section below its first version heading. `--include-history` lists them, and they are never rewritten.
- A line naming both the old and the new spelling is a deliberate fallback: it is never rewritten and is listed once under "Fallbacks kept".
- Codex hooks are rewritten the same way as the Claude hooks: only entries recognised as original AgToosa hooks, custom ones kept, and the file backed up.
- Lists are grouped by file with counts. `--verbose` shows each line, and the preview ends with a one-line summary and the exact next command.
- Emoji stay only on the final result line of each command, for consistency.
- The v0.1.5 tag not being seen as the latest release is out of scope and tracked separately.

## 1. Goal Contract

- Outcome: agtoosa migrate legacy and update show a short, exact plan and can rewrite old Docs/ paths in code, config and tests
- Success proof: `python -m pytest tests/test_case_repair.py tests/test_hook_repair.py tests/test_migration_report.py tests/test_update_project.py tests/test_update_cli.py -q` passes, including a fixture shaped like DreamToosa (`Docs/`, `Docs/Context/`, `Docs/tools/`, `.codex/hooks.json`, `reports/`).

## 2. Acceptance Criteria

- **AC-1**: No preview line has an empty side of an arrow: moves and renames print `src -> dst`, and modify or create lines print `modify FILE` with what changes in it (for example `3 paths` or `4 hooks`).
- **AC-2**: With `update --no-migrate`, the output says the project was not checked and prints no operation count; with migration on, the count equals the number of listed steps. The version status is printed once.
- **AC-3**: A reference written with any earlier spelling of a renamed path (`Docs/Context/x`) is found and translated through every case pair to its final path (`docs/context/x`).
- **AC-4**: A line naming both the old and the new spelling of the same path is listed once under "Fallbacks kept" and never rewritten.
- **AC-5**: `--rewrite-refs` with `--apply` rewrites references in non-Markdown tracked files outside history, records each rewritten file in the migration backup, and `migrate revert <id>` restores them byte for byte.
- **AC-6**: A reference whose translated target does not exist is rewritten only when exactly one tracked file has that name; otherwise it is left unchanged and listed under "Already broken; fix by hand".
- **AC-7**: History files are left out of every list by default, listed with `--include-history`, and never rewritten.
- **AC-8**: Old AgToosa hooks in `.codex/hooks.json` are planned as a modify step that removes only recognised original hooks; custom hooks stay, and a malformed file blocks with a fix instead of being rewritten.
- **AC-9**: Reference lists are grouped as `FILE — N refs`; `--verbose` prints each `FILE:LINE PATH`; the preview ends with a summary line (steps, code refs, documents, already broken, history skipped) and the exact command to apply, including `--rewrite-refs` when code references remain.
- **AC-10**: When the plan has a case rename, the preview says it is done in two Git steps through a temporary name, so case-insensitive disks record it.

## 3. Tasks

- [x] **Task 1.1**: Do: match every earlier spelling of each renamed path, translate through all pairs, mark fallback lines, and classify each reference as code, document, history, already broken or fallback; add `rewrite(root, refs)` returning new file texts and the unique-target fixes. Change only: `agtoosa/workflow/case_repair.py`, `tests/test_case_repair.py`. Leave alone: `case_repair.rename`. Test: nested pairs, a fallback line, a unique and an ambiguous missing target, history paths. Done when: `python -m pytest tests/test_case_repair.py -q`. (AC-3, AC-4, AC-6, AC-7)
- [x] **Task 1.2**: Do: add Codex hook repair mirroring `inspect`, returning new content and actions, and keep the malformed-file blocker. Change only: `agtoosa/workflow/hook_repair.py`, `tests/test_hook_repair.py`. Leave alone: the Claude repair. Test: original, custom and malformed Codex files. Done when: `python -m pytest tests/test_hook_repair.py -q`. (AC-8)
- [x] **Task 1.3**: Do: plan Codex hook edits and the `--rewrite-refs` and `--include-history` options in `_build`, put rewritten files in the backup, and rewrite `notes()` into grouped lists with a summary line and next command, with a `verbose` option. Change only: `agtoosa/workflow/legacy_migrate.py`, `tests/test_migration_report.py`, `tests/test_migration_transaction.py`. Leave alone: blocker rules. Test: DreamToosa-shaped fixture, apply, then revert restoring bytes. Done when: `python -m pytest tests/test_migration_report.py tests/test_migration_transaction.py -q`. (AC-5, AC-7, AC-8, AC-9, AC-10)
- [x] **Task 1.4**: Do: add `--rewrite-refs`, `--include-history` and `--verbose` to `migrate legacy`, print steps as in AC-1 and the two-step rename note, and move the apply command into the summary. Change only: `agtoosa/cli/platform_cmds.py`, `agtoosa/cli/commands/onboarding.py`, `tests/test_migration_report.py`. Leave alone: `migrate revert`. Test: preview text for each op type. Done when: `python -m pytest tests/test_migration_report.py -q`. (AC-1, AC-9, AC-10)
- [x] **Task 1.5**: Do: fix `update_project.summary` step lines, print "Project not checked (--no-migrate)" instead of a count, print the version status once, and keep emoji only on the final line. Change only: `agtoosa/workflow/update_project.py`, `agtoosa/workflow/self_update.py`, `tests/test_update_project.py`, `tests/test_update_cli.py`. Leave alone: install and consent logic. Test: output with and without `--no-migrate`. Done when: `python -m pytest tests/test_update_project.py tests/test_update_cli.py -q`. (AC-1, AC-2)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/legacy_migrate.py`: `list_migrations`, `_build`, `_legacy_docs_dir`
  - Called by: `cmd_migrate` in `agtoosa/cli/platform_cmds.py`, `preview` in `agtoosa/workflow/update_project.py`, `summary` in `agtoosa/workflow/update_project.py`
  - Tests: `test_conversion` in `tests/test_criteria_migration.py`, `test_two_specs_roundtrip_and_keep_their_evidence` in `tests/test_criteria_migration.py`, `test_a_project_converted_by_0_1_1_stays_converted` in `tests/test_criteria_migration.py` and 18 more
- `agtoosa/workflow/update_project.py`: `preview`, `inspect`
  - Called by: nothing outside this file
  - Tests: `test_current_and_changed_scope` in `tests/test_update_project.py`
- `agtoosa/graph/migration.py`: `migrate_preserving_manual`, `backup_database`, `export_manual`
  - Called by: nothing outside this file
  - Tests: `test_migration_makes_backup_first_and_carries_only_manual_state` in `tests/test_manual_preservation.py`, `test_migration_refuses_same_file_and_missing_backup_leaves_old_untouched` in `tests/test_manual_preservation.py`, `test_migration_backup_export_import` in `tests/test_verified_support.py`
- `agtoosa/workflow/old_plan.py`: `has_old_layout`, `old_plan_rows`, `_row_cells`
  - Called by: `load_stories` in `agtoosa/workflow/next_router.py`, `decide` in `agtoosa/workflow/next_router.py`, `onboard` in `agtoosa/workflow/onboard.py` and 1 more
  - Tests: none found
- `agtoosa/workflow/studio_data.py`: `_old_plan_note`
  - Called by: nothing outside this file
  - Tests: none found

## Approval

- 2027-01-01: approved by Navid (spec 5be253911226), recorded by an agent

## Evidence

- 2027-01-01 Task 1.5: `python -m pytest tests/test_case_repair.py tests/test_hook_repair.py tests/test_migration_report.py tests/test_migration_release.py tests/test_update_project.py tests/test_update_cli.py tests/test_update_check.py -q` passed (exit 0)
