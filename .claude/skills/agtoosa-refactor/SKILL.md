---
name: agtoosa-refactor
description: "Plan and apply safe refactors: break dependency cycles, find dead code, roll back a bad change."
---

<!-- agtoosa-managed-skill -->
# Refactor safely

1. `agtoosa graph build` and `agtoosa review` first, to know the starting state.
2. Cycles: `agtoosa refactor decouple` proposes dependency-injection blueprints.
3. Dead code: `agtoosa refactor dead-code` is a dry run. Read it before applying anything.
4. Verify after each step: rebuild the graph, rerun `agtoosa review` and the tests.
5. Undo: `agtoosa refactor backups` lists the ids, then `agtoosa refactor rollback <backup-id>`.

Apply one change at a time so a rollback is small.
