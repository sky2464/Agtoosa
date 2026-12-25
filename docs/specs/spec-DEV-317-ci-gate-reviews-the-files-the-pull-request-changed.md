# DEV-317: CI gate reviews the files the pull request changed

> **Cycle:** DEV-317  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- `review()` lists uncommitted files only, even when it gets a base ref. In CI that list is empty, so the widely-used-code, unindexed-file and affected-story checks look at nothing. The cycle, layer and spec drift checks do not use the list and were real.
- `check_blast_radius` looks for what depends on the file node. The graph records callers on the functions, so it finds only documents. On the files of three merged pull requests it reported nothing. Its two tests pass because they build links to the file by hand.
- Counting direct callers of a file's symbols from other files gives 17 for `spec_authoring.py` and takes 0.16 s for 42 files.
- With a base ref that does not exist, the CI gate gives WARNING and exit code 0, `agtoosa guard --strict` says it is safe to push, and the PR bot says APPROVED with 0 symbols.
- In a repository with only the latest commit, one `git fetch --unshallow` of the base branch made the change list exact and left the project files alone.

### Asked and answered

- **Q1**: When a pull request changes widely used code, what should the gate do? — **Answer:** List it, stay green
- **Q2**: Should the PR bot and the push check follow the same rule as the gate? — **Answer:** Same rule everywhere
- **Q3**: When a check can't see what changed, should it fail? — **Answer:** don't fail just fix it
- **Q4**: Where may the check download missing history by itself? — **Answer:** Everywhere

### Assumptions

- "Don't fail" also covers history that cannot be downloaded: the build passes, the report says "Not checked" and why, and the verdict is WARNING, never green. `--strict` still fails, as the CI gate does today. Told to Navid with Q4, no objection.
- `agtoosa guard --max-blast-radius N` still warns, and blocks with `--strict`, because the person set that limit. Told to Navid with Q2.
- Widely used means 5 or more direct callers in other files. Documents do not count.
- A download never asks for a login and stops after 120 seconds, so a push cannot hang.
- `network.allow_hosts` in the policy file limits what an agent does. It does not limit this download from the repository's own remote.

## 1. Goal Contract

- Outcome: The CI gate, the PR bot and the push check judge every file a branch changed since the base ref, download missing history themselves, list widely used code without raising an alarm, and never show green for a change they did not see.
- Success proof: `tests/test_ci_gate.py` passes with a committed-branch fixture and a latest-commit-only clone, and `agtoosa ci review --base-ref HEAD~1` in a clean checkout prints a Modified Files count equal to the files in `git diff --name-only --diff-filter=ACMR HEAD~1`.

## 2. Acceptance Criteria

- **AC-1**: In a clean checkout whose branch has committed changes to N existing files, `agtoosa ci review --base-ref <ref>` reports Modified Files: N, and the unindexed-file, widely-used-code and affected-story checks run on those files.
- **AC-2**: Uncommitted and untracked files are reviewed together with the committed ones, each file once. Deleted files and files under `.agtoosa/` are left out. A renamed file appears under its new path. Paths with spaces or non-English letters are kept whole.
- **AC-3**: A file that changed only on the base branch after this branch started is not counted.
- **AC-4**: When the base ref or the shared history is missing, the check downloads it from the repository's own remote, on any machine, and then reviews the change. Nothing is downloaded when the history is already there or when no base ref is given.
- **AC-5**: The download never asks for a login, runs no Git hooks, stops after 120 seconds, and changes no project file, local branch or tag.
- **AC-6**: When the history still cannot be read, `agtoosa ci review`, `agtoosa ci check`, `agtoosa ci pr-bot`, `agtoosa review --diff` and `agtoosa guard --base-ref` report "Not checked" with the reason and the verdict WARNING. The exit code is 0, and 1 for the commands that have `--strict` when it is set.
- **AC-7**: A changed file whose symbols have 5 or more direct callers in other files is listed with its number of callers, most used first. The listing changes no verdict and no exit code, with or without `--strict`, in the gate, the PR bot and the guard.
- **AC-8**: `agtoosa guard --max-blast-radius N` gives WARNING for a changed file with N or more callers, and blocks with `--strict`.
- **AC-9**: `agtoosa ci pr-bot --base <ref>` uses the same file list and the same base as the gate for its findings and its symbol table.
- **AC-10**: `agtoosa review` without `--diff` still reviews uncommitted files only, and a clean checkout gives the same verdict and exit code as before.

## Decisions

- **Listing is not an alarm.** In the pull request for DEV-316, 36 of 38 changed symbols counted as high risk. A warning on nearly every pull request is ignored.
- **This replaces the default of DEV-024 AC-4.** The push check blocked at 5 dependents by design. Its check never found real callers; with the check repaired, most pushes would be blocked. The limit is now a choice.
- **Compare from the merge base.** The gate judges the branch, so files that others changed on the base branch are not blamed on it.
- **Runtime risk still warns.** The PR bot keeps its warning for the production traffic tiers P0 and P1, which come from measured traffic.
- **Not in scope:** turning on `strict` in this repository's workflow, protecting `main`, refreshing a base branch that is present but old, the size of the symbol table in the comments, and layer rules that a project can configure.

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Base ref given on the command line | Tampering: a ref that Git reads as an option | A ref that starts with `-` is refused (Task 1.1) |
| Fetch from the repository's remote | Elevation of privilege: a Git hook or a submodule runs code | Hooks and submodules are off for the fetch (AC-5) |
| Fetch on a person's computer | Denial of service: a slow remote or a login prompt holds up a push | No prompt, 120 seconds at most, one fetch per command (AC-5) |
| Fetch output in the report | Information disclosure: a remote address that holds a token | The reason names the remote and branch, never the address or Git's raw output |
| Report | Repudiation: not applicable: the check changes no record | None needed |
| Report | Spoofing: green for a change nobody saw | "Not checked" with the verdict WARNING (AC-6) |

## 3. Tasks

- [x] **Task 1.1**: Find the base, and fetch it when it is missing. **Do:** add a module with `find_change_base(root, base_ref)` that returns the merge base of `base_ref` and HEAD, or a reason why there is none. When Git cannot name a merge base, fetch once and try again: take the remote from the ref (`origin/main` means branch `main` of `origin`; a plain name means `origin`), fetch that branch into `refs/remotes/<remote>/<branch>`, and add `--unshallow` when the repository is shallow. For a ref such as `HEAD~1`, only unshallow. Run the fetch with `core.hooksPath` set to the null device, `--no-tags`, `--no-recurse-submodules`, `GIT_TERMINAL_PROMPT=0`, `GCM_INTERACTIVE=never`, no standard input, its own session and a 120 second limit. Refuse a ref that starts with `-`. Remember the result per folder and ref, so one command fetches at most once. The reason names the remote, the branch and the command to run by hand, never the remote's address or Git's raw output. **Change only:** `agtoosa/workflow/change_base.py`, `tests/test_change_base.py`, `docs/architecture-map.md`. **Leave alone:** `agtoosa/security/safe_git.py`, whose environment hides the person's saved login. **Test:** with local repositories only: a clone with one commit is repaired; history that is present starts no fetch; a missing branch, a missing remote and unrelated histories each give a reason; a timeout gives a reason; a remote address with a token in it does not appear in the reason; branches, tags and project files are the same before and after. **Done when:** `python -m pytest tests/test_change_base.py -q` passes. (AC-4, AC-5)
- [x] **Task 1.2**: Make the changed-file list exact. **Do:** in `changed_files(root, base_ref)`, read uncommitted files with `git status --porcelain -z -uall`, and committed ones with `git diff -z --name-only --diff-filter=ACMR` from the commit that `find_change_base` returns. Split on the NUL character; in status output a rename is followed by its old path, which is skipped. Drop paths under `.agtoosa/` and paths that are not files now. Keep the function's name, arguments and sorted result. **Change only:** `agtoosa/workflow/spec_drift.py`, `tests/test_spec_drift.py`. **Leave alone:** how archived specs are found, which compares with the base ref itself. **Test:** in a temporary Git repository, cover a committed, uncommitted, untracked, deleted and renamed file, a path with a space, a path with an accented letter, a file in `.agtoosa/`, and a base branch that moved on after the branch started. **Done when:** `python -m pytest tests/test_spec_drift.py -q` passes. (AC-2, AC-3)
- [x] **Task 1.3**: Count real callers. **Do:** in `check_blast_radius`, count the distinct files, classes, functions and methods in other files that have a direct edge to the changed file or to a symbol in it, with one query per file. Give the findings the severity INFO, a message with the number of callers and three examples, and sort them by that number, highest first. In the pull request comment (`ci.py`) and the terminal output of `agtoosa review` (`lifecycle_cmd.py`), show INFO findings under the heading "Widely used code you changed", at most 10 and then how many more, and not under the drift alarms. **Change only:** `agtoosa/review/intelligence.py`, `agtoosa/review/ci.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_intelligence.py`, `tests/test_ci_gate.py`. **Leave alone:** the name and arguments of the function, `compute_impact`, and the symbol table. **Test:** a file whose function has 6 callers in other files is listed, one with 4 is not, documents and callers in the same file do not count, and a review with only such a finding is APPROVED with exit code 0 under `--strict`. **Done when:** `python -m pytest tests/test_intelligence.py tests/test_ci_gate.py -q` passes. (AC-7)
- [x] **Task 1.4**: Review the branch's files. **Do:** in `review()`, when the caller passes no `modified_files` and there is a `diff_base`, take them from `changed_files(self.workspace_root, diff_base)`. In `diff_against_git()`, compare with the commit from `find_change_base` and put its reason in `error`. Start the CHECK_FAILED message with "Not checked:" and keep it a WARNING. **Change only:** `agtoosa/review/intelligence.py`, `tests/test_ci_gate.py`. **Leave alone:** `get_git_modified_files`, a list passed in by the caller, folders that are not Git repositories, and the exit code rules of the gate. **Test:** a clean checkout with two committed files reports 2 through `run_ci_gate`; a clone with one commit reports the same after the download; a base that does not exist gives WARNING and "Not checked" from `cmd_ci_review` and `cmd_ci_check`, exit code 0, and 1 with strict; `review()` with no base ref on a clean checkout reports 0 and starts no fetch. **Done when:** `python -m pytest tests/test_ci_gate.py tests/test_intelligence.py -q` passes. (AC-1, AC-4, AC-6, AC-10)
- [x] **Task 1.5**: Give the push check the same rule. **Do:** let `max_blast_radius` default to None in `audit()`, `run_daemon()` and the `--max-blast-radius` option. With None, add the findings as INFO at 5 callers; with a number, keep today's WARNING, and ERROR under strict. With a base ref, take the files from `changed_files`, and when `find_change_base` gives a reason, add a CHECK_FAILED finding "Not checked:" as a WARNING. Print INFO findings without a warning sign. The edit preview uses 5 when the option is not set. **Change only:** `agtoosa/review/guard.py`, `agtoosa/cli/guard_cmd.py`, `agtoosa/cli/main.py`, `tests/test_guard.py`. **Leave alone:** the hook files, cycles, layers, and the unpushed-commit fallback used when no base ref is given. **Test:** widely used code passes `--strict` with exit code 0; the same change with `--max-blast-radius 3 --strict` is BLOCKED; a base ref that does not exist never gives PASSED. **Done when:** `python -m pytest tests/test_guard.py -q` passes. (AC-6, AC-7, AC-8)
- [x] **Task 1.6**: Give the PR bot the same base and rule. **Do:** in `analyze()`, call `self.intelligence.review(diff_base=base_ref)`, and in `get_git_diff_ranges()` compare only with the commit from `find_change_base`, without falling back to `HEAD~1`. Remove the rule that turns the verdict to WARNING for a symbol with 15 or more dependents. Show INFO findings as in the gate comment. **Change only:** `agtoosa/review/pr_bot.py`, `tests/test_pr_bot.py`. **Leave alone:** the symbol table, the production risk tiers and how the comment is posted. **Test:** a branch that changes one function with 20 callers is APPROVED and lists it; a base that does not exist gives WARNING and "Not checked"; a P1 tier still gives WARNING. **Done when:** `python -m pytest tests/test_pr_bot.py -q` passes. (AC-6, AC-7, AC-9)
- [x] **Task 1.7**: Explain it. **Do:** below the gate commands, add at most eight sentences: which files are compared, that missing history is downloaded from the repository's own remote on any machine, what "Not checked" means, that widely used code is listed and never fails, and how to set a limit with `--max-blast-radius`. **Change only:** `docs/power-users.md`. **Leave alone:** the GitHub Action section, which belongs to DEV-314. **Test:** none; this is text only. **Done when:** `python -m pytest tests/test_ci_gate.py -q` passes. (AC-4, AC-6, AC-7, AC-8)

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

## Approval

- 2026-12-24: approved by Navid (spec 8ee48cab818c), recorded by an agent

## Evidence

- 2026-12-24 Task 1.1: `.venv/bin/python -m pytest -q -n 4 tests/test_change_base.py` passed (exit 0)
- 2026-12-24 Task 1.2: `.venv/bin/python -m pytest -q -n 4 tests/test_spec_drift.py` passed (exit 0)
- 2026-12-24 Task 1.3: `.venv/bin/python -m pytest -q -n 4 tests/test_intelligence.py tests/test_ci_gate.py` passed (exit 0)
- 2026-12-24 Task 1.4: `.venv/bin/python -m pytest -q -n 4 tests/test_ci_gate.py tests/test_intelligence.py` passed (exit 0)
- 2026-12-24 Task 1.5: `.venv/bin/python -m pytest -q -n 4 tests/test_guard.py` passed (exit 0)
- 2026-12-24 Task 1.6: `.venv/bin/python -m pytest -q -n 4 tests/test_pr_bot.py` passed (exit 0)
- 2026-12-24 Task 1.7: `.venv/bin/python -m pytest -q -n 4 tests/test_ci_gate.py` passed (exit 0)
