---
name: agi-build
description: "Internal track (Agtoosa repo only): build one engine task test-first and keep the measurements honest."
---

<!-- agtoosa-managed-skill -->
# Build an engine task

0. Run `agtoosa track --request engine`. If it says the track is not engine or this is not the Agtoosa repository, say these skills are for developing Agtoosa itself and stop.
1. Write the failing test or add the new gold case first. Never lower a floor in the gold manifest to pass.
2. Make the change, then `PYTHONPATH=. python scripts/evaluate_graph_quality.py` and compare with before.
3. `rm -f .agtoosa/graph.db*`, `agtoosa graph build`, then `agtoosa review --strict`.
4. `agtoosa build <DEV-id> --done --test "<test command>"` ticks the task.
