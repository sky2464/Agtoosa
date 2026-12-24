---
name: ag-plan
description: Turn a request into an approved spec with acceptance criteria and tasks. Sets the project up on first use.
---

<!-- agtoosa-managed-skill -->
# Plan the work

0. `agtoosa track` first: follow the plan rules it prints for the current track.
1. First use only: `agtoosa init --no-input --name <name> --goal "<one sentence>"` (skip if `.agtoosa/` exists).
2. Small bug or chore with no spec needed: `agtoosa task "<what>"`, then stop.
3. Otherwise: `agtoosa spec new "<title>" --goal "<goal>"`. For a suggestion from a scan: `agtoosa spec new --from-scan <scan id> --item SCAN-n`. Ask at most two questions, only if the goal or the proof is unclear.
4. Read the linked code, callers and tests it lists; they are suggestions. Fill in acceptance criteria that can be checked, and tasks small enough for one sitting that name, in backticks, the files that will change.
5. Run `agtoosa spec clarify <DEV-id>`, `agtoosa spec checklist <DEV-id>` and `agtoosa spec analyze <DEV-id>` until there are no must-fix gaps.
6. Approve with `agtoosa spec approve <DEV-id>` (defaults to git user.name or the OS user; optional `--by NAME`); `agtoosa spec verify <DEV-id>` confirms the signed approval.

Do not start building before the spec is approved.
