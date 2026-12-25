# The simple flow: plan, build, ship

From a terminal there are six commands: `onboard`, `spec`, `next`, `query`, `status` and `ship`. `agtoosa` alone prints one state line and at most two next steps, and `agtoosa help all` lists every other command. `/ag` uses only these six.

Three steps and one entry point, installed as portable `SKILL.md` skills with `python -m agtoosa skill install --workflows` (default writes `.agents/skills`, `.opencode/skills`, `.claude/skills` and every workflow as an OpenCode slash command in `.opencode/commands/<name>.md`; `-t agents` writes only the portable `.agents/skills` location, and `-t opencode` adds the `.opencode/commands/` slash commands). `agtoosa setup` installs the same workflow skills and OpenCode slash commands for the chosen target, including `-t opencode`. `/ag-handoff` saves local state between sessions. This repository checks in its own `.opencode/commands/` files (dogfood).

| Skill | What it does | CLI underneath |
|---|---|---|
| `ag` | Takes a plain request to a build-ready spec, then offers to build it; with no request, names the one next step | `onboard`, `query`, `spec`, `next`, `status`, `ship` |
| `ag-next` | Names the one next step with its linked code and tests, and which skill takes it; with nothing open it offers untested code from the graph: `/ag-plan` (spec), `/ag-build` or `/ag-ship` (aliases `/Next`, `Naxt`, `ag-Next`, `Agtoosa Next`) | `status plan`, `status git`, `next dry` |
| `ag-plan` | Request to build-ready spec; sets the project up the first time; quick bugs become tasks | `init`, `graph build`, `spec new/analyze`, `spec approve`, `task add` |
| `ag-build` | Builds one task from its work order, runs the architecture review, then the test, and ticks it | `next dry --json`, `graph impact`, `review --strict`, `build --done --test`, `checkpoint` |
| `ag-ship` | Readiness check, then release, retro, commit and merge to `main` | `ship --readiness`, `--release`, `ship retro`, `ci review` |
| `ag-handoff` | Writes `docs/handoffs/SESSION.md` so a fresh AI session knows what is done and what is next | `handoff --session` |
| `ag-status` | Shows `docs/Master-Plan.md` read-only: open and delivered work with linked code and tests, health score, findings with fixes, git activity and the one next step | `status plan`, `status git`, `next dry` |

`/ag` and `/ag-plan` interview you before they write anything. They read the project first, tell you what they already know, and ask one question at a time, each built on your last answer. A full spec takes at least two questions; a small task is asked about only when something is unclear. Then the request is rewritten as a work order: what to do, what to change, what to leave alone, how to test it and when it is done. A new full spec cannot be marked ready until your answers, or your OK to its assumptions, are recorded in it.

Review is a step inside build and the guard hooks, not a separate command. `/ag-status` reviews the plan itself (ported from legacy `/agtoosa-status`), not code changes. `agtoosa spec approve <DEV-id>` checks a spec, marks it Build-ready and records who ran it; your AI may run it, and no signature from you is needed unless the policy requires one ([policy.md](policy.md)); this replaces the legacy `/agtoosa-next` sequential approval contract. `ag-ship` asks for no go-ahead: once readiness passes it releases, commits, pushes and merges to `main` on green CI. Confirming a checkpoint, deploying and maintenance stay with a person. The router (`agtoosa skill route "<phrase>"`) maps plain phrases such as "plan this", "build the next task", "ship it" or "what next" to these skills. The earlier `agtoosa-spec`, `agtoosa-review`, `agtoosa-explore`, `agtoosa-refactor` and `agtoosa-architecture` skills remain.

## Developing Agtoosa with its own commands (dogfood)

Inside the Agtoosa repository the same `/ag` skills serve two kinds of work, and `agtoosa track` tells the AI which one this is.

| Track | For | Plans against | Extra rules for build and ship |
|---|---|---|---|
| `engine` | Internal logic: parser, graph, core, evaluator | EPIC-002 and engine specs, with a measurable claim first | Failing test or new gold label first, run the evaluator, never lower a floor, rebuild the graph from scratch before the gate, update `docs/knowledge-coverage.md` |
| `product` (default) | Next specs from the Master-Plan queue | `docs/Master-Plan.md` via `agtoosa next dry` | One task at a time, keep the CLI thin, move the row out of the queue when shipped |

- `agtoosa track engine`, `agtoosa track product` or `agtoosa track auto` sets it for this working copy (stored in `.agtoosa/track.json`, not committed).
- One request can override it: words like "engine", "internal" or "logic" in the request select `engine` without changing the setting. `agtoosa track --request <words>` shows what would apply.
- Outside the Agtoosa repository the track is always `product` and the command refuses to set one.
- `/ag`, `/ag-next`, `/ag-plan`, `/ag-build`, `/ag-status` and `/ag-handoff` run `agtoosa track` first and follow the rules it prints.

### Always-internal shortcuts: `/agi-status`, `/agi`, `/agi-plan`, `/agi-build`, `/agi-ship`

The `i` is for internal. These five skills always use the engine track, whatever `agtoosa track` is set to, so you can say `/agi-build` without any setup. They are installed only in the Agtoosa repository; onboarding any other project skips them and removes copies an earlier version installed. Each starts by running `agtoosa track --request engine`; outside the Agtoosa repository that does not report the engine track, and the skill stops and says it is for developing Agtoosa itself. `/agi-status` is a read-only report of open EPIC-002 work, measured gaps and the next engine step. Use `/ag-*` for product specs and `/agi-*` for engine work.

Verification: `tests/test_next_router.py`, `tests/test_workflow_skills.py` and `tests/test_spec_authoring.py` cover the `agtoosa next` router and `/ag-*` / `/agi-*` skill naming.
