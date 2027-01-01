# Merging parallel stories (DEV-353)

Every story that ships changes the same lines of `CHANGELOG.md`, `docs/Master-Plan.md` and `docs/plan/plan.json`. Agtoosa merges those three files by story instead of by line.

## Locally

```bash
agtoosa merge-driver install
```

This adds three lines to `.gitattributes` and sets `merge.agtoosa-plan.driver` in this clone's git config (git config is not committed, so each clone runs it once). After that, `git merge` and `git rebase`:

- keep every changelog entry and table row from both sides, once each;
- keep the Shipped row when one side shipped a story;
- join the stories of a release row and count its progress again;
- drop queue rows of stories the merged plan lists as shipped;
- merge `plan.json` as data, so two new stories never get mixed together, and a done status wins.

Anything else stays a normal conflict, including a `plan.json` value changed differently on both sides. Clones set up before `plan.json` was covered need nothing new: the git config is the same, and `.gitattributes` is committed. When `agtoosa` is missing or too old, git's own merge runs instead.

## On GitHub

GitHub's merge button does not run merge drivers. `.github/workflows/agtoosa-pr-heal.yml` runs after every push to main and merges main into each open pull request of the repository with the driver. A pull request with a conflict in any other file is left alone and listed in the job summary.

The merge commit carries the name of the author of the branch's last own commit. A bot author there would become a `Co-authored-by` line on main when the pull request is squashed.

Pushes made with the default `GITHUB_TOKEN` do not start other workflows. To have the pull request's checks run again on the updated branch, add a fine-grained token with "Contents: read and write" as the repository secret `AGTOOSA_PR_HEAL_TOKEN`. Without the token, a pull request that GitHub can already merge is left alone, and one that needed the driver waits for its next push.

## What `main` requires

`main` accepts a pull request when `Tests passed`, `Verify Architectural Invariants` and `verify` are green, and auto-merge is on, so `gh pr merge --squash --auto` leaves the merge to GitHub. `Tests passed` sums up every job of `pytest.yml`. Changes only in `docs/`, `Formula/` or top-level Markdown run the whole suite once on Linux; anything else also runs the second Python version, the grammars and four Windows shards. A commit added after a green run is compared with that run, so archiving a story does not start Windows again. Pushes to `main` always run everything. `scripts/ci_scope.py` makes that choice.

To see the settings: `gh api repos/sky2464/Agtoosa/branches/main/protection`. Branches do not have to be up to date with `main`, no review is required, and force-pushes to `main` are refused. If a required job is renamed, change the setting too, or every pull request waits for a check that never reports.
