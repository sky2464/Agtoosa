---
name: ag-handoff
description: "Save a local session handoff so a fresh AI session knows what is done, what is next and what only this chat knew."
---

<!-- agtoosa-managed-skill -->
# Hand off this session

0. `agtoosa track` first: follow the plan, build and ship rules it prints for the current track.
1. `agtoosa handoff --session` writes `docs/handoffs/SESSION.md` with the next lifecycle decision, active story, recent commits, uncommitted files and plan state.
2. `agtoosa next dry` shows the active story's linked code and tests from the graph. Name the ones the next session should open first in a note.
3. Add what only this session knows by running it again with repeated `--note "..."` options: decisions made, failed attempts, files touched, next command. Never include secrets, tokens, private URLs or raw transcripts.
4. Read the handoff back once and confirm it names one next step and no stale claims; the Master-Plan and spec files remain the source of truth for done work.
5. Say the handoff path and the single next command to run in a fresh session. Suggest committing `docs/handoffs/SESSION.md` when the person wants it shared.
