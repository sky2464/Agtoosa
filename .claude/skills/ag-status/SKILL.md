---
name: ag-status
description: Review the Master-Plan (/ag-status): health score, findings with fixes, git activity and the one next step; read-only.
---

<!-- agtoosa-managed-skill -->
# Review the Master-Plan

0. `agtoosa track` first: follow the rules it prints for the current track.
1. Read-only: never edit `docs/Master-Plan.md`, specs, git state or any file. Report findings and tick nothing; every finding names the command that fixes it.
2. `agtoosa status plan` parses `docs/Master-Plan.md` and scores it from independent factors: story rows, spec links, orphan specs, rows without specs, plan/spec status agreement, stale in-progress work and evidence. Unknown factors stay unknown; never count them as healthy.
3. `agtoosa status git` summarises story activity from commit subjects, and `agtoosa next dry` names the one next step.
4. Read `docs/Master-Plan.md` too for the legacy review checks the score does not cover (AgToosa-legacy `docs/AgToosa_Status.md`, commit `3f0ea7a`): placeholder values like `[name]`, `[YYYY-MM-DD]` or `[DEV-XX]`, delivered stories missing a done note, blocked or stale items, and status drift between the queue and specs. Cite the file or command behind each finding.
5. Present a short review: the health score and factors, findings grouped as errors, warnings and info (each with `Fix with:` and a command), git activity, and the one next step. If `docs/Master-Plan.md` is missing, say so and point to `ag-plan`.
