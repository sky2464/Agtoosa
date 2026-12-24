---
name: agi-status
description: "Internal track (Agtoosa repo only): report engine-track status, open EPIC-002 tasks and measured gaps."
---

<!-- agtoosa-managed-skill -->
# Agtoosa internal: where does engine work stand?

0. Run `agtoosa track --request engine`. If it says the track is not engine or this is not the Agtoosa repository, say these skills are for developing Agtoosa itself and stop.
1. Read-only status report: do not edit files or tick tasks.
2. `agtoosa spec EPIC-002` lists open checkboxes, `agtoosa ledger` shows measured capabilities, and `docs/knowledge-coverage.md` says what is measured, limited and not done.
3. Report the open EPIC-002 tasks, the measured gaps, and the one next engine step with a measurable claim. Name `agi-plan` if no spec covers it, `agi-build` if it has open tasks, or `agi-ship` if done.
