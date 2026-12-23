# Planning (`agtoosa plan`)

The plan lives in `docs/plan/plan.json` and everything works offline and deterministically.

```json
{"version": 1, "holidays": ["2026-12-25"],
 "people": {"ana": {"days_per_week": 5, "off": ["2026-12-30"]}},
 "stories": {"DEV-001": {"title": "...", "status": "ready", "estimate": 2, "actual": null,
                         "depends_on": [], "assignee": "ana", "due": "2026-12-31", "tags": ["web"]}}}
```

Statuses: backlog, ready, in_progress, blocked, done.

| Command | What it does |
|---|---|
| `plan init`, `plan sync`, `plan set DEV-1 key=value...`, `plan check` | Create, sync from specs and Master-Plan (keeps person-set values), edit, validate (cycles, unknown dependencies) |
| `plan schedule [--start D]` | Earliest start and finish and the critical path. Unestimated stories count as one day and are flagged |
| `plan capacity [--start D --end D]` | Available vs loaded days per person (part-time, days off, holidays) |
| `plan view board\|list\|timeline\|portfolio` | Views over the plan |
| `plan estimate DEV-1`, `plan errors` | Suggest an estimate from similar finished stories (names its sources, or says too few); estimate error and bias |
| `plan what-if --slip DEV-1=5d --drop DEV-2 --add DEV-9=3d:DEV-1` | Compare schedules on a copy; the plan is never written |
| `plan forecast [--seed N --rounds N]` | Seeded 50% and 80% finish dates from past actual/estimate ratios with sample size; insufficient history shows only the existing schedule |
| `plan import FILE [--map col=field] [--dry-run]`, `plan import --undo`, `plan export --format csv\|json\|yaml` | Move plans in and out. CSV, JSON, YAML and MS Project XML are read; Excel is not (save as CSV). Invalid rows are skipped and listed; dropped columns appear in a loss report; imported text is untrusted |
| `plan report --since DATE\|REF` | Finished, in progress, blocked, newly added, next and unknown, each line citing its source |
| `plan advise [--accept ID\|--ignore ID]` | Deterministic risk, optimization and insight suggestions. Accepting records the decision and never edits the plan |
| `plan rules run [--dry-run]` | Opt-in rules in `docs/plan/rules.json` (`"enabled": true`). Triggers: `status_changed`, `task_added`, `due_soon`. Actions: `set_status`, `add_task`, `notice` only. One pass per run, so rules cannot loop; every firing is appended to `docs/plan/rules.log.jsonl` |
| `plan reconcile [--events F] [--apply\|--undo]`, `plan report --digest`, `plan act ACTION TARGET` | Agentic project manager (DEV-280): reconcile from git, PR and CI events, digest, gated actions. See [project-manager.md](project-manager.md) |
| `build DEV-n --dispatch` | Run an approved spec as bounded agent runs (DEV-281). See [agent-runs.md](agent-runs.md) |
