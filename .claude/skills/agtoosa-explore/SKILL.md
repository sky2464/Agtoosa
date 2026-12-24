---
name: agtoosa-explore
description: "Find where code lives and what depends on it: search, explain a symbol, trace a path, size the blast radius."
---

<!-- agtoosa-managed-skill -->
# Explore the codebase

1. `agtoosa graph build` if the graph is missing or stale (`agtoosa graph status` shows freshness).
2. Find: `agtoosa query "<question>" --budget 1500` for a token-budgeted context pack.
3. Understand one symbol: `agtoosa graph explain <symbol>` for definition, callers, callees.
4. Connect two things: `agtoosa graph path <from> <to>`.
5. Before changing something: `agtoosa graph impact <symbol>` for upstream blast radius.
6. Which code and tests belong to a story: `agtoosa query project "which code and tests support DEV-n?"`.

If a name is ambiguous the command lists candidates. Rerun with the exact node id.
