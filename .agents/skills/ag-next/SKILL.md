---
name: ag-next
description: "Review the Master-Plan (/ag-status) and suggest the next step for /ag-plan (spec), /ag-build or /ag-ship (aliases /Next, Naxt, ag-Next, Agtoosa Next)."
---

<!-- agtoosa-managed-skill -->
# Agtoosa: review the plan and hand off the next step

Aliases: `/Next`, "Naxt", "ag-Next", "Agtoosa Next".

0. `agtoosa track` first: follow the rules it prints for the current track.
1. `agtoosa next dry` names the one next step, why, the code and tests the project graph links to it, and the slash command that takes it.
2. `agtoosa status plan` reviews `docs/Master-Plan.md` read-only and `agtoosa status git` summarises story activity. Mention a finding only if it changes the next step.
3. Hand off to the slash command it names: `/ag-plan` when the story needs a spec, `/ag-build` when tasks are open or a review is due, `/ag-ship` when all tasks are done, or when a finished story is still in the queue.
4. Nothing open: say so, then offer the code it suggests from the graph, or one plan finding to fix, as the next `/ag-plan` request. Let the person pick.
5. Never edit the plan or start more than one step. Say the one next step and the slash command it goes to, then do it.
