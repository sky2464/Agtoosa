# Merging parallel stories (DEV-353)

Every story that ships changes the same lines of `CHANGELOG.md` and `docs/Master-Plan.md`. Agtoosa merges those two files by story instead of by line.

## Locally

```bash
agtoosa merge-driver install
```

This adds two lines to `.gitattributes` and sets `merge.agtoosa-plan.driver` in this clone's git config (git config is not committed, so each clone runs it once). After that, `git merge` and `git rebase`:

- keep every changelog entry and table row from both sides, once each;
- keep the Shipped row when one side shipped a story;
- join the stories of a release row and count its progress again;
- drop queue rows of stories the merged plan lists as shipped.

Anything else stays a normal conflict. When `agtoosa` is missing or too old, git's own merge runs instead.

## On GitHub

GitHub's merge button does not run merge drivers. `.github/workflows/agtoosa-pr-heal.yml` runs after every push to main and merges main into each open pull request of the repository with the driver. A pull request with a conflict in any other file is left alone and listed in the job summary.

Pushes made with the default `GITHUB_TOKEN` do not start other workflows. To have the pull request's checks run again on the updated branch, add a fine-grained token with "Contents: read and write" as the repository secret `AGTOOSA_PR_HEAL_TOKEN`.
