---
name: ag-build
description: Build the next task of an approved spec, check it, and tick it off. Includes the architecture review.
---

<!-- agtoosa-managed-skill -->
# Build the next task

0. `agtoosa track` first: follow the build rules it prints for the current track.
1. `agtoosa next dry` or `agtoosa spec <DEV-id>` to find the open task. Build one task only.
2. `agtoosa graph build`, then make the change.
3. `agtoosa build <DEV-id> --done --test "<test command>"` runs the test and, if green, ticks the task and commits with a `Task:` trailer.
4. `agtoosa review --strict` must pass before moving on. Fix the cause, not the check.
5. Stop at a human checkpoint if the spec has one: `agtoosa checkpoint status <DEV-id>`.
6. Repeat from step 1 until no tasks are open, then suggest `ag-ship`.

If a test fails twice, stop and say what you tried. Do not edit the spec to pass.
