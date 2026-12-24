# Agentic project manager (DEV-280)

The plan (`docs/plan/plan.json`) keeps itself true from git, PR and CI events. Nothing binding happens without a person.

## Reconcile

```
agtoosa plan reconcile [--events FILE] [--apply] [--undo]
```

Without `--events` it reads recent git commits. `FILE` is JSON with `commits`, `prs` and `ci`, or raw `gh api` output under `pulls` and `runs`. Only PR titles, branch names and commit subject lines name stories (a body that merely mentions a dependency does not).

| Event | Plan change (each with its source event) |
|---|---|
| Open PR or commit names a backlog or ready story | status `in_progress`, `start` set, estimate suggested from similar finished stories |
| PR merged | status `done`, `actual` in working days |
| CI fails on an in-progress story | status `blocked` with `blocked_reason: ci` |
| CI passes again | back to `in_progress`, only if CI caused the block |

Done stories are never reopened and unknown story ids are listed, not added. A run is a dry run unless `--apply`. `--undo` reverses the last applied run and leaves any field a person edited since.

## Dependencies

Plan sync reads each spec's Dependencies section. Text that says a story feeds, gates, is used by, is independent of or does not require another is not a dependency. A loop among finished stories is ignored; a loop among open stories stops the schedule and the digest and is reported by `agtoosa status plan` (DEV-310). `agtoosa plan sync --dry-run` shows how many stories would change.

## Digest

`agtoosa plan report --digest [--weekly] [--events FILE]` lists blocked, stale (no activity for 7 days), over-estimate and dependency-slip work, the next story to start, and decision cards waiting for a person. `agtoosa maintainer plan --events FILE [--apply-plan]` prints the same digest and reconciles as part of the maintainer routine. The scheduled workflow `.github/workflows/agtoosa-project-manager.yml` posts a dry-run reconcile and digest to the job summary each weekday.

## Actions

`agtoosa plan act ACTION TARGET [--approve]`

- Automatic, file-based, deletable drafts in `.agtoosa/project-manager/drafts/`: `propose_next`, `draft_spec`, `draft_issue`, `draft_pr_description`.
- Gated: `create_issue`, `merge`, `tag`, `publish`. Without approval they become a pending decision card (`.agtoosa/project-manager/pending/`). `--approve` counts only from a person at an interactive terminal; even then this tool only reports the action as approved for the scheduler and never performs it.

## Limits and ledger

Writes stop when the run queue is paused by a usage limit (DEV-249), when a repo circuit breaker is open (`--breaker-open`, or any open breaker in the maintainer plan, DEV-251), or when one run would make more than 25 changes. Every reconcile change, undo and action is appended to the evidence ledger (`.agtoosa/evidence/<story>.jsonl`, `PROJECT-MANAGER.jsonl` for run-level entries) with `kind: project_manager`; these entries never count as acceptance proof.
