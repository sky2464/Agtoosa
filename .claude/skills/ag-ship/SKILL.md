---
name: ag-ship
description: "Check a finished story is ready, then release it: changelog, archive, plan update, short retro."
---

<!-- agtoosa-managed-skill -->
# Ship a story

1. `agtoosa ship <DEV-id> --readiness` lists blockers (open tasks, unproven criteria, a forged approval). Report them and stop if any. `agtoosa next dry --story <DEV-id>` shows the story's linked code, tests and criteria no test cites.
2. With no blockers, do the rest without asking for approval or showing a preview: running `ag-ship` is the go-ahead.
3. `agtoosa ship <DEV-id> --release`, then `agtoosa ship retro <DEV-id>`. Retro follow-ups stay proposals until a person approves them.
4. Commit the story's changes on a branch (create one if on `main`). `agtoosa graph build`, then `agtoosa ci review --base-ref origin/main` checks the whole branch as CI does. Push, open a pull request if there is none, wait for CI and merge it into `main` when green.
5. Stop and report instead of merging if CI fails, there is a conflict or the merge is refused. Never force-push or bypass branch protection.
6. Deploying (`--deploy`) is only for a person at a terminal. Never run it yourself.

Say what shipped and what the follow-ups are in a few lines.
