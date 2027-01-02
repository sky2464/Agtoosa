# Ship phase, revert, debug and QA (DEV-230, DEV-231, DEV-229)

## Ship phase

- `agtoosa ship DEV-n --readiness` lists critical failures (open tasks, a forged approval, or no signed approval when the policy requires one, unproven criteria,
  tampered evidence files, dead Master-Plan links) and warnings (uncommitted changes outside `docs/`).
- `agtoosa ship DEV-n --release [--release-version 1.2.0]` refuses on any critical item and says why. Otherwise, in one run:
  adds a `CHANGELOG.md` entry (under the story's target version, or `## Unreleased` or the given version in a project without a
  [versioning rule](release-planning.md)), moves the spec to
  `docs/archive/specs/` with status Shipped, updates the Master-Plan status and links, and removes the story's row from
  the Next Development Queue with a Shipped row noted. Evidence and approvals stay verifiable after archiving.
- `agtoosa ship all --readiness` runs the launch checklist for the whole project. A must-have that is not met exits 1; the rest only
  warns. See [trust for teams](guides/team-trust-roadmap.md).
- `agtoosa ship <version> [--readiness]` checks or closes a whole planned version: it dates the changelog and marks the version
  released in the Master-Plan. The command never tags or publishes; `/ag-ship` does that next. See [release planning](release-planning.md).
- `agtoosa ship follow-up [--json]` reads GitHub once and shows failed checks, an unpublished version and an old Homebrew
  formula, each with its next step. It changes nothing and says unknown when GitHub cannot be read.
- `agtoosa ship retro DEV-n` writes `docs/retros/<date>-<story>.md` (Keep / Stop / Start from the evidence ledger,
  amendment count and failed runs) and up to five follow-ups as `[PENDING]` items, also appended to
  `.agtoosa/proposals/pending.jsonl`. Nothing is added to specs or the plan until a person approves it.
- `--deploy` runs the `deploy:` command in `.agtoosa/ship.yml` only for a person at a terminal who types the story id.

## Logical-unit revert

`agtoosa revert <unit> [--apply]` with `DEV-n`, `DEV-n:Task 1.2` or `DEV-n:phase-1` (every `Task 1.*`).
Units resolve through the `Task:` trailer that `agtoosa build --done` writes, then the `DEV-n:` subject prefix.
Dry-run is the default and prints the commits newest first plus later commits that touch the same files.
`--apply` needs a clean tree, creates `git revert` commits (history is never rewritten), reopens the ticked tasks
and sets the spec to Reopened. A conflict aborts and restores the branch, listing the conflicting files.
Merge commits in a unit are refused. Commits made before the trailer existed resolve by story only.

## Debug

`agtoosa debug start <name> [--mode quick|deep]`, then `repro <name> "<cmd>"` (must fail), `phase <name> <n> "<notes>"`,
`link-test <name> <path[::test]>`, `instrument <name> "<note>"` and `status <name>`.
Quick needs phases 1 to 3 and a recorded repro. Deep needs all six phases, instrumentation notes and a regression test link.
Sessions live in `.agtoosa/debug/<name>.json` with a rendered `.md`.

## QA

- `agtoosa qa plan DEV-n [--map AC-1=tests/x.py::t] [--smoke AC-1]` maps criteria to tests. Tests are found when a test
  function names an `AC-n` in a file that names the story id. Uncovered criteria are listed.
- `agtoosa qa run DEV-n [--smoke]` runs the mapped tests, reports `passing/total` and uncovered criteria, records each run in
  the evidence ledger (so `evidence check` and `verify` see it) and captures a `bug` task per failing criterion.
- `agtoosa qa select [files...]` lists tests in the blast radius of the changed files' symbols (default: git working tree).

## What one request allows next

`agtoosa next step "<request>" [--json]` answers with one action: `answer`, `save`, `ask`, `interview`, `plan`,
`authorize`, `edit`, `verify`, `reconcile`, `done`, `paused`, `blocked` or `wait`. The assistant does the editing and
testing and reports back with `--edited`, `--verification passed|failed` and `--reconciled`. The command changes no project file;
in a project with Autopilot it keeps a local checkpoint, so `next step continue` works in a later session.
A commit, push, spend, deployment or publication is only allowed after `--authorized <effect>` records the person's yes.

A "save it for later" request is recorded as a proposed idea (`IDEA-…`) under `## Ideas` in the Master-Plan, or in
`.agtoosa/ideas.md` until there is a plan. An idea has no story number, version or task until you decide to plan it.
