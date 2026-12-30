---
description: "Build the next task of a build-ready spec, check it, and tick it off. Includes the architecture review."
---

<!-- agtoosa-managed-command -->
# Build the next task

0. `agtoosa track --request "<request>"` first, with the person's words or the story title: follow the build rules it prints.
1. `agtoosa graph build`. If the spec has a `## Work Packages` table and you can start several agents, use lanes: `agtoosa lane create <DEV-id>` opens the next wave with a handoff file per lane, one agent works in each and commits there, and `agtoosa lane merge <DEV-id>` checks and merges them. Repeat until no package waits, then do step 5 for each task. If it says "Parallel lanes ran sequentially", go on with one task.
   Otherwise `agtoosa next dry --json`. For an open task it holds the work order: the task, its criteria, the code to read and the tests that cover it. `agtoosa spec <DEV-id>` shows the whole story. Build one task only.
2. Before changing shared code: `agtoosa graph impact <symbol>` for what depends on it.
3. Make the change, with a test that cites the story and criterion (`# DEV-n AC-n`), so the graph links the proof.
4. `agtoosa graph build`, then `agtoosa review --strict` must pass. Run it before step 5: it reads uncommitted files only. Fix the cause, not the check.
5. Stage the change with `git add`. `agtoosa build <DEV-id> --done --test "<test command>"` runs the test and, if green, ticks the task and commits with a `Task:` trailer.
6. Stop at a human checkpoint if the spec has one: `agtoosa checkpoint status <DEV-id>`.
7. Repeat from step 1 until no tasks are open, then suggest `ag-ship`.

If a test fails twice, stop and say what you tried. Do not edit the spec to pass.

Words typed after the command: $ARGUMENTS
