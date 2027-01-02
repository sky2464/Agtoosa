---
description: "Check a finished story is ready and merge it; when it completes a version, publish the release too."
---

<!-- agtoosa-managed-command -->
# Ship a story

`/ag-ship` and `/ag ship` are equivalent. Default to the current finished story; if ambiguous, ask which story. Only explicit `all` selects all ready stories for the current version. Never pass these skill options to the CLI.

For `--finish vX.Y.Z`, skip steps 0 through 7. Run `gh release view vX.Y.Z --json tagName,isDraft,publishedAt,url`. Unless the tag matches exactly, is not a draft and has a publication date, report status and stop. Otherwise verify the assets and complete only outstanding post-release guide steps, checking for existing PRs and tap updates first. Never create or change tags in this mode.

0. `agtoosa track --request "<request>"` first, with the person's words or the story title: follow the ship rules it prints.
1. `agtoosa ship <DEV-id> --readiness` lists blockers (open tasks, unproven criteria, a forged approval). Report them and stop if any. `agtoosa next dry --story <DEV-id>` shows the story's linked code, tests and criteria no test cites.
2. With no blockers, do the rest without asking for approval or showing a preview: running `ag-ship` is the go-ahead.
3. Commit the story's changes on a branch (create one if on `main`). `agtoosa graph build`, then `agtoosa ci review --base-ref origin/main` checks the whole branch as CI does, and `agtoosa test scope --base-ref origin/main --run` runs only the related tests, once per version of the code. Do not run the full test suite locally: CI runs it, on more systems than this one. Run no other test command here, and do not record proof again: `agtoosa build --done` already recorded it for each criterion its tests cite.
4. `agtoosa ship <DEV-id> --release`, then `agtoosa ship retro <DEV-id>`, and commit these documents. Retro follow-ups stay proposals until a person approves them. Several stories for one version share one pull request and one such commit.
5. Push once, open a pull request if there is none, and run `gh pr merge --auto`: GitHub merges into `main` when green. Then stop and report, unless this completes a version (step 7). Never watch, poll or loop on CI; its result changes nothing you do now.
   If a check fails later, fix it on the same branch and push again; the archived story still owns the fix. If auto-merge is off or there are no required checks, do not wait for CI: stop and report the pull request link so a person merges it.
   Stop and report instead of merging if there is a conflict or the merge is refused. Never force-push or bypass branch protection.
6. Deploying (`--deploy`) is only for a person at a terminal. Never run it yourself.
7. Publishing the version is part of shipping, not a question to ask. The changelog line goes under the story's target version. In step 4, when `agtoosa release` shows every story of that version done, close the version in the same pull request: `agtoosa ship <version> --readiness`, set the version in the files it names, then `agtoosa ship <version>` dates the changelog and updates the plan. After step 5:
   - If a workflow on `main` tags the version after merge (`.github/workflows/release-on-merge.yml`), stop once auto-merge is on: report the pull request link, the tag CI will create and `/ag ship --finish <tag>`. Do not wait, tag or publish yourself. Otherwise:
   - Wait once, with one blocking command, for the merge, and once for CI on the merged commit (`gh run watch <run-id>`). This is the one wait a release needs.
   - Before tagging, write what you saw to a JSON file (`tag`, `sha`, `merged`, `authorized`, `checks`, `required_checks`, `remote_tag_sha`, `publish`, `unrelated_staged`, `versions`, `open_stories`, `missing_evidence`) and run `agtoosa next step "release it" --release-facts <file>`. Push a tag only when it says `ready to tag`.
   - When that run is green, tag the merged commit as `agtoosa ship <version>` printed and push the tag. Follow the project's release guide if it has one. If pushing a tag does not publish by itself, run `gh release create <tag> --verify-tag --generate-notes`.
   - If the tag triggers automated publication and `--wait` was not requested, return immediately after the push. Give the Actions URL (workflow page if the run is not listed yet), tag and `/ag ship --finish <tag>` for pending verification or Homebrew work. Report publication as pending, not shipped. Do not watch or poll.
   - With `--wait`, wait once for automated publication and stop on failure. For this path or synchronous publication, check that `gh release view <tag>` shows the release, then do the steps the guide lists after it.
   Stop and report without tagging if that run is not green or the tag exists already. Never move, reuse or delete a tag. If the project's own rules keep publishing for a person, stop before the tag and give the command.

Say what shipped, in which version, and what the follow-ups are in a few lines.

Words typed after the command: $ARGUMENTS
