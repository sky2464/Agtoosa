---
description: "Check a finished story is ready, then release it: changelog, archive, plan update, short retro."
---

<!-- agtoosa-managed-command -->
# Ship a story

0. `agtoosa track --request "<request>"` first, with the person's words or the story title: follow the ship rules it prints.
1. `agtoosa ship <DEV-id> --readiness` lists blockers (open tasks, unproven criteria, a forged approval). Report them and stop if any. `agtoosa next dry --story <DEV-id>` shows the story's linked code, tests and criteria no test cites.
2. With no blockers, do the rest without asking for approval or showing a preview: running `ag-ship` is the go-ahead.
3. `agtoosa ship <DEV-id> --release`, then `agtoosa ship retro <DEV-id>`. Retro follow-ups stay proposals until a person approves them.
4. Commit the story's changes on a branch (create one if on `main`). `agtoosa graph build`, then `agtoosa ci review --base-ref origin/main` checks the whole branch as CI does. Push, open a pull request if there is none, wait for CI and merge it into `main` when green.
5. Stop and report instead of merging if CI fails, there is a conflict or the merge is refused. Never force-push or bypass branch protection.
6. Deploying (`--deploy`) is only for a person at a terminal. Never run it yourself.
7. The changelog line goes under the story's target version. When `agtoosa release` shows every story of that version done, say so and offer to release it. After a yes: `agtoosa ship <version> --readiness`, set the version in the files it names, then `agtoosa ship <version>` dates the changelog and updates the plan. Merge that, then leave tagging and publishing to the person unless they asked for it.

Say what shipped, in which version, and what the follow-ups are in a few lines.

Words typed after the command: $ARGUMENTS
