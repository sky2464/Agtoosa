---
name: ag-next
description: Review the Master-Plan (/ag-status) and suggest the next step for /ag-plan (spec), /ag-build or /ag-ship (aliases /Next, Naxt, ag-Next, Agtoosa Next).
---

<!-- agtoosa-managed-skill -->
# Agtoosa: review the plan and hand off the next step

Aliases: `/Next`, "Naxt", "ag-Next", "Agtoosa Next".

0. `agtoosa track` first: follow the rules it prints for the current track.
1. `agtoosa status plan` reviews `docs/Master-Plan.md` read-only: health score, findings with fixes, stale work and plan/spec drift. `agtoosa status git` summarises story activity.
2. `agtoosa next dry` names the one next step and why. Report the plan findings and the one next step in a short summary.
3. Suggest which skill should take that step: `/ag-plan` when the story needs a spec, `/ag-build` when tasks are open, or `/ag-ship` when all tasks are done and the review is approved.
4. Never edit the plan or start more than one step. Say the one next step and the skill it goes to, then do it.
