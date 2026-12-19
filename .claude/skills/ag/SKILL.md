---
name: ag
description: Start here (/ag): look at the project state and say which step is next (plan, build or ship).
---

<!-- agtoosa-managed-skill -->
# Agtoosa: what is next?

0. `agtoosa track` shows whether this work is `engine` (internal logic) or `product` (next specs) and the rules for it. Say "engine" or "internal logic" in a request to use the engine track for it.
1. `agtoosa next dry` shows the next step and why, without running anything.
2. No project yet (no `docs/` or `.agtoosa/`): run the plan skill, which sets the project up first.
3. No approved spec for the work: use `ag-plan`.
4. An approved spec with open tasks: use `ag-build`.
5. All tasks done: use `ag-ship`.
6. Not sure where things are: `agtoosa hello` for a calm summary, or `agtoosa-explore` to look at the code.
7. Pausing or clearing the chat: use `ag-handoff` to write a local handoff file.

Say the one next step in a sentence, then do it. Do not start a second step in the same turn.
