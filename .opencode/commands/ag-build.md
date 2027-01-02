---
description: "Build the next task of a build-ready spec, check it, and tick it off. Includes the architecture review."
---

<!-- agtoosa-managed-command -->
# Build the next task

0. `agtoosa track --request "<request>"` first, with the person's words or the story title: follow the build rules it prints. Then `agtoosa graph build`, once.
1. If the spec has a `## Work Packages` table and you can start several agents, use lanes: `agtoosa lane create <DEV-id>` opens the next wave with a handoff file per lane, one agent works in each and commits there, and `agtoosa lane merge <DEV-id>` checks and merges them. Repeat until no package waits, then do step 4 for each task. If it says "Parallel lanes ran sequentially", go on with one task.
   Otherwise `agtoosa next dry --json`. For an open task it holds the work order: the task, its criteria, the code to read and the tests that cover it. `agtoosa spec <DEV-id>` shows the whole story. Build one task only.
2. Before changing shared code: `agtoosa graph impact <symbol>` for what depends on it.
3. Make the change, with a test that cites the story and criterion (`# DEV-n AC-n`), so the graph links the proof.
4. `agtoosa build <DEV-id> --done --test "<test command>"` finishes the task: it refreshes the graph, runs the strict architecture review and the test, then ticks the task and commits the files it names with a `Task:` trailer. It stops at the first failure and commits nothing. Fix the cause, not the check, and run it again. It lists changed files it left out: `git add` first any that belong to the task.
5. Stop at a human checkpoint if the spec has one: `agtoosa checkpoint status <DEV-id>`.
6. Repeat from step 1 until no tasks are open, then suggest `ag-ship`.

If a test fails twice, stop and say what you tried. Do not edit the spec to pass.

Words typed after the command: $ARGUMENTS
