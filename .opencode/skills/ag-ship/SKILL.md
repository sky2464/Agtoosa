---
name: ag-ship
description: Check a finished story is ready, then release it: changelog, archive, plan update, short retro.
---

<!-- agtoosa-managed-skill -->
# Ship a story

1. `agtoosa ship <DEV-id> --readiness` lists blockers (open tasks, missing approval, unproven criteria). Report them and stop if any.
2. With no blockers and the person's go-ahead: `agtoosa ship <DEV-id> --release`.
3. `agtoosa ship retro <DEV-id>` writes a short retro and proposes follow-ups. They are proposals until a person approves them.
4. Deploying (`--deploy`) is only for a person at a terminal. Never run it yourself.

Say what shipped and what the follow-ups are in a few lines.
