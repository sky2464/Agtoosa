# Plan health: count finished stories left in the queue

## Intent
`agtoosa status plan` scored 100 while DEV-272, DEV-275 and DEV-276 sat in queue
tables with finished specs. The score should be trustworthy.

## Goals
- Report a queued row whose spec says finished.
- Treat "Delivered" as finished.
- Show 100 only when every known factor passes completely.

## Non-goals
- No edits to `docs/Master-Plan.md`, specs or approvals. The three rows stay until
  the owner releases or moves them.
- No change to the evidence factor or to stale-evidence handling.

## Approaches
- **A. Infer from the table (chosen).** A table with `Story` and `Spec` columns and
  no `Status` column holds open work. No plan edits; works on other plans. Relies on
  a table-layout convention.
- **B. Add a Status column to queue tables.** Explicit, but needs hand edits, misses
  plans without it and collides with DEV-288 plan sync.
- Rejected: guessing from headings, which breaks on rename.

## Design (all in `agtoosa/workflow/plan_health.py`)
- `parse_plan` remembers each table's header and marks a row `queued` when the header
  has `Story` and `Spec` and no `Status`.
- Add `delivered` to `DONE_WORDS` and to the row status pattern.
- `factor_consistency` also checks queued rows with no status: a finished spec is a
  mismatch, reported as `DEV-n: still queued, spec says '...'`.
- `health` caps the score at 99 when any known factor is below 1.0.

## Tests
In `tests/test_platform_tools.py`, with a temp workspace: queued row with finished
spec is reported; queued row with open spec is not; "Delivered" agrees on both sides;
a table with a Status column is not treated as a queue; one failure among many rows
never rounds to 100.

## Expected result on this repository
The count depends on the plan being read. The dry run on the DEV-288 branch, whose plan
moves delivered stories to a Delivered table, found 3 mismatches (99). The plan on
`origin/main` still queues DEV-278 to DEV-286, so this branch reports 12 (98).

## Review changes
- A table with a `State`, `Shipped`, `Delivered` or `Done` column is not a queue.
- The suggested fix starts with `agtoosa ship DEV-n --readiness`, because a release can
  be refused (approval, evidence, existing changelog entry).
