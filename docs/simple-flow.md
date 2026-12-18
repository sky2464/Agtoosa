# The simple flow: plan, build, ship

Three steps and one entry point, installed as skills with `agtoosa skill install` (Claude Code shows each as a slash command). `/ag-handoff` saves local state between sessions.

| Skill | What it does | CLI underneath |
|---|---|---|
| `ag` | Looks at the project and names the one next step | `next dry`, `hello` |
| `ag-plan` | Request to approved spec; sets the project up the first time; quick bugs become tasks | `init`, `spec new/verify`, `task` |
| `ag-build` | Builds one task, runs the test, ticks it, runs the architecture review | `build --done --test`, `review --strict`, `checkpoint` |
| `ag-ship` | Readiness check, then release and retro | `ship --readiness`, `--release`, `ship retro` |
| `ag-handoff` | Writes `docs/handoffs/SESSION.md` so a fresh AI session knows what is done and what is next | `handoff --session` |

Review is a step inside build and the guard hooks, not a separate command. Approving a spec, confirming a checkpoint and deploying stay with a person; the skills say so and the CLI enforces it. The router (`agtoosa skill route "<phrase>"`) maps plain phrases such as "plan this", "build the next task", "ship it" or "what next" to these skills. The earlier `agtoosa-spec`, `agtoosa-review`, `agtoosa-explore`, `agtoosa-refactor` and `agtoosa-architecture` skills remain.

## Developing Agtoosa with its own commands (dogfood)

Inside the Agtoosa repository the same `/ag` skills serve two kinds of work, and `agtoosa track` tells the AI which one this is.

| Track | For | Plans against | Extra rules for build and ship |
|---|---|---|---|
| `engine` | Internal logic: parser, graph, core, evaluator | EPIC-002 and engine specs, with a measurable claim first | Failing test or new gold label first, run the evaluator, never lower a floor, rebuild the graph from scratch before the gate, update `docs/knowledge-coverage.md` |
| `product` (default) | Next specs from the Master-Plan queue | `docs/Master-Plan.md` via `agtoosa next dry` | One task at a time, keep the CLI thin, move the row out of the queue when shipped |

- `agtoosa track engine`, `agtoosa track product` or `agtoosa track auto` sets it for this working copy (stored in `.agtoosa/track.json`, not committed).
- One request can override it: words like "engine", "internal" or "logic" in the request select `engine` without changing the setting. `agtoosa track --request <words>` shows what would apply.
- Outside the Agtoosa repository the track is always `product` and the command refuses to set one.
- `/ag`, `/ag-plan`, `/ag-build` and `/ag-handoff` run `agtoosa track` first and follow the rules it prints.

### Always-internal shortcuts: `/agi`, `/agi-plan`, `/agi-build`, `/agi-ship`

The `i` is for internal. These four skills always use the engine track, whatever `agtoosa track` is set to, so you can say `/agi-build` without any setup. Each starts by running `agtoosa track --request engine`; outside the Agtoosa repository that does not report the engine track, and the skill stops and says it is for developing Agtoosa itself. Use `/ag-*` for product specs and `/agi-*` for engine work.
