---
name: agi
description: "Internal track (Agtoosa repo only): show the next engine-improvement step."
---

<!-- agtoosa-managed-skill -->
# Agtoosa internal: what is next?

0. Run `agtoosa track --request engine`. If it says the track is not engine or this is not the Agtoosa repository, say these skills are for developing Agtoosa itself and stop.
1. Read the engine rules it prints, use `agtoosa next dry` to see what the plan has next (take it only if it is engine work), and read `docs/specs/epic-002-measured-parity-and-knowledge-coverage.md` for what is open.
2. `docs/knowledge-coverage.md` lists what is measured and what is not. Pick the item with a measurable claim.
3. Name the one next step: `agi-plan` if no spec covers it, `agi-build` if a spec has open tasks, `agi-ship` if done.
