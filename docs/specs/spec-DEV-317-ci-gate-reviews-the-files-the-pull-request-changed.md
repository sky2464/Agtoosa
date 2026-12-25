# DEV-317: CI gate reviews the files the pull request changed

> **Cycle:** DEV-317  
> **Status:** Planned  
> **Type:** story

---

## 1. Goal Contract

- Outcome: The CI gate and the PR bot judge every file a branch changed since the base ref, and never approve when that list cannot be read.
- Success proof: `tests/test_ci_gate.py` passes with a committed-branch fixture, and `agtoosa ci review --base-ref HEAD~1` in a clean checkout prints a Modified Files count equal to the files in `git diff --name-only --diff-filter=ACMR HEAD~1`.

## 2. Acceptance Criteria

- **AC-1**: In a clean checkout whose branch has committed changes to N existing files, `agtoosa ci review --base-ref <ref>` reports Modified Files: N, and the blast-radius, unindexed-file and affected-story checks run on those files.
- **AC-2**: Uncommitted and untracked files are reviewed together with the committed ones, each file once. Deleted files and files under `.agtoosa/` are left out. A renamed file appears under its new path. Paths with spaces or non-English letters are kept whole.
- **AC-3**: When the base ref does not exist, or shares no history with HEAD, inside a git repository, `agtoosa ci review`, `agtoosa ci check` and `agtoosa review --diff <ref>` report CHECK_FAILED as an error, the verdict is BLOCKED and the exit code is 1, with or without `--strict`. The message says to fetch the full history.
- **AC-4**: `agtoosa ci pr-bot --base <ref>` uses the same file list and the same base ref for its drift alarms and spec drift check.
- **AC-5**: `agtoosa review` without `--diff` still reviews uncommitted files only, and a clean checkout gives the same verdict and exit code as before.
- **AC-6**: Without `--strict`, a new blast-radius or unindexed-file warning on a committed file gives the verdict WARNING and exit code 0.
- **AC-7**: A file that changed only on the base branch after this branch started is not counted.

## Decisions

- **The unreadable base ref blocks even without `--strict`.** A gate that cannot see the change has checked nothing. This follows DEV-308, where the drift gate also fails closed.
- **Warnings on committed files stay warnings.** Pull requests will start to show blast-radius warnings that were hidden before. `agtoosa review --diff <ref> --strict` can now fail where it passed.
- **Compare from the merge base.** The gate judges the branch, so files that others changed on the base branch are not blamed on it.
- **The gate's own folder is not a change.** A repository that does not ignore `.agtoosa/` would otherwise always show at least one modified file.
- **Not in scope:** turning on `strict` in this repository's workflow, protecting `main`, and layer rules that a project can configure.

## 3. Tasks

- [ ] **Task 1.1**: Make the changed-file list exact. **Do:** in `changed_files(root, base_ref)`, read uncommitted files with `git status --porcelain -z -uall`, and committed ones with `git diff -z --name-only --diff-filter=ACMR <merge base of base_ref and HEAD>`. Split on the NUL character; in status output a rename is followed by its old path, which is skipped. Drop paths under `.agtoosa/` and paths that are not files now. Keep the function's name, arguments and sorted list result. **Change only:** `agtoosa/workflow/spec_drift.py`, `tests/test_spec_drift.py`. **Leave alone:** how archived specs are found, which compares with the base ref itself. **Test:** in a temporary git repository, cover a committed, uncommitted, untracked, deleted and renamed file, a path with a space, a path with an accented letter, a file in `.agtoosa/`, and a base branch that moved on after the branch started. **Done when:** `python -m pytest tests/test_spec_drift.py -q` passes. (AC-2, AC-7)
- [ ] **Task 1.2**: Review that list. **Do:** in `review()`, when the caller passes no `modified_files`, take them from `changed_files(self.workspace_root, diff_base)`. Nothing else in `review()` changes, so the existing checks and the printed count use the new list. **Change only:** `agtoosa/review/intelligence.py`, `tests/test_ci_gate.py`. **Leave alone:** `get_git_modified_files`, which the guard still uses, and a list passed in by the caller, which still wins. **Test:** a clean checkout with two committed files reports 2 through `run_ci_gate`; a committed file missing from the graph gives WARNING and exit code 0, and exit code 1 with strict; `review()` with no base ref on the same checkout reports 0. **Done when:** `python -m pytest tests/test_ci_gate.py tests/test_intelligence.py -q` passes. (AC-1, AC-5, AC-6)
- [ ] **Task 1.3**: Block when the base ref cannot be read. **Do:** in `diff_against_git()`, set `error` when `git merge-base <base_ref> HEAD` fails inside a git repository, with a message that says to fetch the full history (`fetch-depth: 0` in GitHub Actions). In `review()`, raise that CHECK_FAILED finding from WARNING to ERROR. **Change only:** `agtoosa/review/intelligence.py`, `tests/test_ci_gate.py`. **Leave alone:** folders that are not git repositories, which behave as before, and the exit code rules in the CI gate, which already return 1 for BLOCKED. **Test:** a base ref that does not exist and a base branch with unrelated history each give BLOCKED and exit code 1 from `cmd_ci_review` and `cmd_ci_check`, without strict. **Done when:** `python -m pytest tests/test_ci_gate.py tests/test_intelligence.py -q` passes. (AC-3)
- [ ] **Task 1.4**: Give the PR bot the same list. **Do:** in `PRReviewEngine.analyze()`, call `self.intelligence.review(diff_base=base_ref)` instead of `review()`. **Change only:** `agtoosa/review/pr_bot.py`, `tests/test_pr_bot.py`. **Leave alone:** the bot's own line-range diff and its comment layout. **Test:** a branch with one committed file that is missing from the graph now shows that finding in the result of `analyze(base_ref=...)`. **Done when:** `python -m pytest tests/test_pr_bot.py -q` passes. (AC-4)
- [ ] **Task 1.5**: Explain the gate. **Do:** below the gate commands, add at most six sentences: which files are compared, that warnings fail only with `--strict`, and that an unreadable base ref always fails and is fixed by fetching the full history. **Change only:** `docs/power-users.md`. **Leave alone:** the GitHub Action section, which belongs to DEV-314. **Test:** none; this is text only. **Done when:** `python -m pytest tests/test_ci_gate.py -q` passes. (AC-1, AC-3, AC-6)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/spec_drift.py`: `newly_archived_specs`
  - Called by: `check_spec_drift` in `agtoosa/review/intelligence.py`
  - Tests: none found
- `agtoosa/review/pr_bot.py`: `get_git_diff_ranges`, `PRReviewEngine`, `analyze`
  - Called by: `cmd_ci_pr_bot` in `agtoosa/cli/lifecycle_cmd.py`
  - Tests: `setUp` in `tests/test_pr_bot.py`, `test_pr_analysis_with_routes_and_events` in `tests/test_pr_bot.py`, `test_markdown_comment_formatting` in `tests/test_pr_bot.py` and 2 more
- `agtoosa/review/intelligence.py`: `check_blast_radius`, `_inside_git_tree`, `diff_against_git`
  - Called by: `audit` in `agtoosa/review/guard.py`
  - Tests: `test_format_approved_verdict` in `tests/test_ci_gate.py`, `test_format_blocked_with_drift_alarms` in `tests/test_ci_gate.py`, `test_a_federated_repositorys_own_drift_does_not_block_the_workspace` in `tests/test_federation_isolation.py` and 17 more
- `agtoosa/workflow/auto_refresh.py`: `changed_files`
  - Called by: nothing outside this file
  - Tests: `test_no_change_reports_nothing` in `tests/test_auto_refresh.py`, `test_added_file_is_detected_and_indexed` in `tests/test_auto_refresh.py`, `test_edited_file_is_detected_and_reindexed` in `tests/test_auto_refresh.py` and 8 more
- `agtoosa/workflow/testing_scope.py`: `changed_files`
  - Called by: nothing outside this file
  - Tests: `test_testing_scope_and_tracker` in `tests/test_verified_workflow_g.py`
