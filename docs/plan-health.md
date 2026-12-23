# Plan health and dashboard

`agtoosa status plan [--json] [--html FILE]` scores the Master-Plan from independent factors: plan has story rows, spec links
resolve, no orphan specs, rows have specs, plan matches spec status, in-progress freshness (git), evidence proven.
A factor that cannot be measured is **unknown**; it is shown as unknown and excluded from the score, never counted as healthy.
A table with `Story` and `Spec` columns and no status column (`Status`, `State`, `Shipped`, `Delivered` or `Done`) holds queued work, so a finished spec there is a mismatch. The score shows 100 only when every known factor passes completely (DEV-293). Each problem lists a fix. `agtoosa status git` summarises story activity from commit subjects. The `/ag-status` skill runs this review read-only, adds the Master-Plan checks from legacy `AgToosa_Status.md` and reports findings with the one next step.
`--html` writes a single offline file (inline CSS, no scripts, no network) built only from local files.
