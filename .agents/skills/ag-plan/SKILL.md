---
name: ag-plan
description: "Turn a request into a build-ready spec with acceptance criteria and tasks. Sets the project up on first use."
---

<!-- agtoosa-managed-skill -->
# Plan the work

0. `agtoosa track` first: follow the plan rules it prints for the current track.
1. First use only: `agtoosa init --no-input --name <name> --goal "<one sentence>"` (skip if `.agtoosa/` exists).
2. Small bug or chore with no spec needed: `agtoosa task add "<what>"`, then stop.
3. `agtoosa graph build`, so the spec starts from the code as it is now.
4. `agtoosa spec new "<title>" --goal "<goal>"`. For a suggestion from a scan: `agtoosa spec new --from-scan <scan id> --item SCAN-n`. Ask at most two questions, only if the goal or the proof is unclear.
5. Read the linked code, callers and tests it lists; they are suggestions. `agtoosa graph impact <symbol>` shows what else a change would reach. Fill in acceptance criteria that can be checked, and tasks small enough for one sitting that name, in backticks, the files that will change. Those names link the story to its code in the graph.
6. Run `agtoosa spec clarify <DEV-id>`, `agtoosa spec checklist <DEV-id>` and `agtoosa spec analyze <DEV-id>` until there are no must-fix gaps.
7. Tell the person the goal, criteria and tasks in a few lines, then run `agtoosa spec approve <DEV-id>`: it checks the spec again and marks it ready to build. Do not wait for a signature. Only if a command says the policy requires a signed approval, ask the person to run it; `agtoosa spec verify <DEV-id>` confirms that one.

Do not start building before the spec is marked Build-ready.
