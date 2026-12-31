# DEV-353: Parallel stories merge without plan conflicts

> **Cycle:** DEV-353  
> **Status:** ✅ Shipped  
> **Target version:** 0.0.7  
> **Change:** feature  
> **Type:** story

---

## Interview

No interview was held: Navid asked on 2026-12-30 that "agtoosa should be smart so no conflict in future", after eight pull requests in one day each conflicted on the same lines.

### Found without asking

- Every story that ships writes `CHANGELOG.md` (one entry) and `docs/Master-Plan.md` (a Delivered row, its queue row removed, and the `N of M stories done` line of its release). Two stories built at the same time always change those same lines, so every second pull request conflicts.
- On 2026-12-30, 35 file merges in pull requests #295 to #305 conflicted, all in these two files.
- GitHub's merge button and its "Resolve conflicts" page do not run custom git merge drivers, so a local driver alone cannot make the GitHub panel green.

### Assumptions

These were chosen by Perplexity, not by Navid, and are easy to change later.

- A merge driver plus a workflow that takes main into open pull requests is enough; changelog fragment files were not chosen because they change how `agtoosa ship` writes the changelog.
- The progress line is counted from the Shipped and Done rows of the merged plan; `agtoosa release` still recounts from the specs.
- The workflow only updates branches of this repository, never forks.

## 1. Goal Contract

- Outcome: Two stories shipped side by side merge without a conflict in `CHANGELOG.md` or `docs/Master-Plan.md`, locally and on GitHub.
- Success proof: `python -m pytest tests/test_plan_merge.py -q` passes, and replaying the 35 conflicted merges of 2026-12-30 through the driver leaves no conflict.

## 2. Acceptance Criteria

- **AC-1**: Merging two branches that each shipped a story keeps both changelog entries once, both Delivered rows, drops both queue rows, joins the story lists of one release row and counts its progress again.
- **AC-2**: A conflict the driver does not understand, such as two edits of the same paragraph, is left with normal conflict markers; an agtoosa that is missing or too old falls back to git's own merge.
- **AC-3**: `agtoosa merge-driver install` adds the two `.gitattributes` lines once and sets the driver in the clone's git config, and a real `git merge` then has no conflict.
- **AC-4**: After every push to main, `.github/workflows/agtoosa-pr-heal.yml` merges main into each open pull request of the repository with the driver and pushes it; a pull request with any other conflict is left alone and listed in the job summary.

## 3. Tasks

- [x] **Task 1**: Do: add `agtoosa/workflow/plan_merge.py` with a keyed three-way merge for the two files, and `agtoosa merge-driver install|run`. Change only: `agtoosa/workflow/plan_merge.py`, `agtoosa/cli/release_cmd.py`, `agtoosa/cli/main.py`, `.gitattributes`, `tests/test_plan_merge.py`. Test: shipped stories on both sides, release rows, prose conflicts, a missing tool and a real git merge. Done when: `python -m pytest tests/test_plan_merge.py -q` passes. (AC-1, AC-2, AC-3)
- [x] **Task 2**: Do: add the workflow that takes main into open pull requests. Change only: `.github/workflows/agtoosa-pr-heal.yml`, `docs/merge-driver.md`. Done when: the workflow runs on a push to main. (AC-4)

## 4. Dependencies

- DEV-343 (shipped): the release table this merge counts.
