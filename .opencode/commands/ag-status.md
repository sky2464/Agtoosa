---
description: "Show the Master-Plan: what is open and delivered, linked code and tests, plan health with fixes, and the one next step; read-only."
---

<!-- agtoosa-managed-command -->
# Show the Master-Plan and how healthy it is

0. `agtoosa track --request "<request>"` first: follow the status rules it prints. Then `agtoosa ship follow-up`, once: open your answer with a failed or unfinished item and its next step; if all is finished or unknown, leave it out.
1. Read-only: never edit `docs/Master-Plan.md`, specs, git state or any file. Tick nothing; every finding names the command that fixes it.
2. `agtoosa status plan` prints the plan from `docs/Master-Plan.md`: each wave and open epic with its state, then every open story with its tasks and, from the project graph, its code, tests and criteria no test cites. Below that is the health score. Unknown factors stay unknown; never count them as healthy. If it says there is no graph, run `agtoosa graph build` and repeat.
3. `agtoosa release` shows each planned version with its stories, any story without a fitting version, and the next version by the project's rule. `agtoosa status git` summarises story activity from commit subjects, and `agtoosa next dry` names the one next step.
4. Read `docs/Master-Plan.md` for what the score does not cover (from AgToosa-legacy `docs/AgToosa_Status.md`, commit `3f0ea7a`): placeholder values like `[name]` or `[YYYY-MM-DD]`, and text that no longer matches the work.
5. Answer in this order:
   - The plan table, always shown, then the planned versions and the open stories with their linked code and tests.
   - Findings, worst first, each with `Fix with:` and a command.
   - The one next step and the slash command that takes it.

If `docs/Master-Plan.md` is missing, say so and point to `ag-plan`.

Words typed after the command: $ARGUMENTS
