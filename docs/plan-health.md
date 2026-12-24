# Plan health and dashboard

`agtoosa status plan` opens with the Master-Plan: each wave and open epic with its state, then every open story with its tasks and, when the graph is built, its code files, tests and the criteria no test cites (`overview` in `--json`, DEV-310). The health score follows.

`agtoosa status plan [--json] [--html FILE]` scores the Master-Plan from independent factors: plan has story rows, spec links
resolve, no orphan specs, rows have specs, plan matches spec status, headings match the work (a wave or epic that still says planned after all its stories are done), dependencies have no loops, in-progress freshness (git), evidence proven.
A factor that cannot be measured is **unknown**; it is shown as unknown and excluded from the score, never counted as healthy.
A table with `Story` and `Spec` columns and no status column (`Status`, `State`, `Shipped`, `Delivered` or `Done`) holds queued work, so a finished spec there is a mismatch. The score shows 100 only when every known factor passes completely (DEV-293). Each problem lists a fix. `agtoosa status git` summarises story activity from commit subjects. The `/ag-status` skill shows the plan and this review read-only, adds the Master-Plan checks from legacy `AgToosa_Status.md` and reports findings with the one next step.
`--html` writes a single offline file (inline CSS, no scripts, no network) built only from local files.
