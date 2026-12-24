---
name: agi-plan
description: "Internal track (Agtoosa repo only): plan an engine change with a measurable claim first."
---

<!-- agtoosa-managed-skill -->
# Plan an engine change

0. Run `agtoosa track --request engine`. If it says the track is not engine or this is not the Agtoosa repository, say these skills are for developing Agtoosa itself and stop.
1. State the claim as a number or a failing case (for example a gold-label recall) before any code.
2. `agtoosa spec new "<title>"` naming the engine modules touched; criteria must be checkable by a test or by `scripts/evaluate_graph_quality.py`.
3. Run `agtoosa spec analyze <DEV-id>` until there are no must-fix gaps, then run `agtoosa spec approve <DEV-id>` to mark it ready to build; `agtoosa spec verify <DEV-id>` confirms a signed approval where the policy requires one.
