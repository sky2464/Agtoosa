# The simple flow: plan, build, ship

From a terminal there are six commands: `onboard`, `spec`, `next`, `query`, `status` and `ship`. `agtoosa` alone prints one state line and at most two next steps, and `agtoosa help all` lists every other command. `/ag` uses only these six.

There are five everyday slash commands: one entry point, three steps and a status view.

<!-- AGTOOSA_COMMANDS_START -->
| Command | What it does |
|---|---|
| `/ag` | Start here: turn a plain request into a build-ready spec. With no request, or as `/ag next`, do the one next step in the plan. |
| `/ag-plan` | Turn a request into a build-ready spec with acceptance criteria and tasks. Sets the project up on first use. |
| `/ag-build` | Build the next task of a build-ready spec, check it, and tick it off. Includes the architecture review. |
| `/ag-ship` | Check a finished story is ready and merge it; when it completes a version, publish the release too. |
| `/ag-status` | Show the Master-Plan: what is open and delivered, linked code and tests, plan health with fixes, and the one next step; read-only. |
<!-- AGTOOSA_COMMANDS_END -->

`/ag` reads the words you type after it. `/ag next`, or `/ag` alone, reviews the plan and does the one next step. Anything else is a request, even `/ag next to the cart, add a button`. In plain words, "next", "Naxt" and "Agtoosa Next" lead to `/ag` too; they are not slash commands of their own.

`agtoosa onboard` and `agtoosa setup` install them for Claude Code (`.claude/skills`), OpenCode (`.opencode/commands`), Cursor (`.cursor/commands`), GitHub Copilot (`.github/prompts`), Windsurf (`.windsurf/workflows`) and Gemini CLI (`.gemini/commands`), plus the portable `.agents/skills` folder. `-t <tool>` picks one tool.

## Advanced commands

These are for power users. Add them with `agtoosa skill install --workflows --advanced` and take them out with `agtoosa skill remove --advanced`. Setup refreshes the ones you have and never adds them on its own. A file you wrote yourself is never changed.

<!-- AGTOOSA_ADVANCED_COMMANDS_START -->
| Command | What it does |
|---|---|
| `/ag-handoff` | Save a local session handoff so a fresh AI session knows what is done, what is next and what only this chat knew. |
| `/agtoosa-explore` | Find where code lives and what depends on it: search, explain a symbol, trace a path, size the blast radius. |
| `/agtoosa-review` | Check a change against architecture rules before committing: cycles, layer boundaries, CI gate, PR review. |
| `/agtoosa-refactor` | Plan and apply safe refactors: break dependency cycles, find dead code, roll back a bad change. |
| `/agtoosa-architecture` | Produce and check architecture documentation: C4 diagrams, wiki, audit, attestation. |
| `/ag-sync` | Power users: keep GitHub issues matching the Master-Plan. Only when asked. |
<!-- AGTOOSA_ADVANCED_COMMANDS_END -->

`agtoosa tracker enable` adds `/ag-sync` alone.

## Commands that were removed

Setup deletes the copies an earlier version installed.

| Before | Now |
|---|---|
| `/ag-next` | `/ag next` |
| `/agtoosa-spec` | `/ag-status` to read a story, `/ag-ship` to check it can ship |
| `/agi`, `/agi-status`, `/agi-plan`, `/agi-build`, `/agi-ship` | `/ag`, `/ag-status`, `/ag-plan`, `/ag-build`, `/ag-ship` on the engine track |

## How the steps behave

`/ag` and `/ag-plan` interview you before they write anything. They read the project first, tell you what they already know, and ask one question at a time, each built on your last answer. There is no question quota: it asks only what would change the work, stops once scope, exclusions, constraints, proof and risks are settled, and pauses instead of repeating a question that goes nowhere. A small task is asked about only when something is unclear. Then the request is rewritten as a work order: what to do, what to change, what to leave alone, how to test it and when it is done. A new full spec cannot be marked ready until your answers, or your OK to its assumptions, are recorded in it.

Review is a step inside build and the guard hooks, not a separate command. `/ag-status` reviews the plan itself (ported from legacy `/agtoosa-status`), not code changes. `agtoosa spec approve <DEV-id>` checks a spec, marks it Build-ready and records who ran it; your AI may run it, and no signature from you is needed unless the policy requires one ([policy.md](policy.md)); this replaces the legacy `/agtoosa-next` sequential approval contract. `ag-ship` asks for no go-ahead: once readiness passes it releases, commits, pushes and merges to `main` on green CI. When the story completes a version, it also tags the merged commit and publishes the release, unless the project's rules keep that for a person. Confirming a checkpoint, deploying and maintenance stay with a person. The router (`agtoosa skill route "<phrase>"`) maps plain phrases such as "plan this", "build the next task", "ship it" or "what next" to these skills.

## Developing Agtoosa with its own commands (dogfood)

Inside the Agtoosa repository the same `/ag` skills serve two kinds of work, and `agtoosa track` tells the AI which one this is.

| Track | For | Plans against | Extra rules for build and ship |
|---|---|---|---|
| `engine` | Internal logic: parser, graph, core, evaluator | EPIC-002 and engine specs, with a measurable claim first | Failing test or new gold label first, run the evaluator, never lower a floor, rebuild the graph from scratch before the gate, update `docs/knowledge-coverage.md` |
| `product` (default) | Next specs from the Master-Plan queue | `docs/Master-Plan.md` via `agtoosa next dry` | One task at a time, keep the CLI thin, move the row out of the queue when shipped |

- `agtoosa track engine`, `agtoosa track product` or `agtoosa track auto` sets it for this working copy (stored in `.agtoosa/track.json`, not committed).
- One request can override it: words like "engine", "internal" or "logic" in the request select `engine` without changing the setting. `agtoosa track --request <words>` shows what would apply.
- Outside the Agtoosa repository the track is always `product` and the command refuses to set one.
- `/ag-plan`, `/ag-build`, `/ag-ship` and `/ag-status` run `agtoosa track --request` with your words first and follow the rules it prints. `/ag` hands the next step to one of them.

Verification: `tests/test_command_surface.py`, `tests/test_docs_truth.py`, `tests/test_next_router.py` and `tests/test_workflow_skills.py`.

## Without slash commands (Autopilot)

Running `agtoosa onboard` in a project turns Autopilot on. Opening a folder never does. The instructions Agtoosa adds
ask your assistant to check what a plain request allows (`agtoosa skill route "<your words>" --json`) before editing.

| Mode | What happens |
|---|---|
| `auto` (default) | Clear requests are built and checked; you are asked only about real decisions |
| `guided` | Same, and the assistant says why before it acts |
| `manual` or `off` | Nothing happens unless you type an Agtoosa command |

Switch with `agtoosa onboard --autopilot <mode>`. In a set-up project this changes only the mode.

| Assistant | Plain requests |
|---|---|
| Codex and others reading `AGENTS.md`, OpenCode, Claude Code, Cursor, Windsurf, Copilot | Yes, as instructions the assistant follows |
| Gemini CLI | No project instructions are written; use `/ag` |

Agtoosa does not intercept prompts. A host that ignores its instructions still has every `/ag` command.
`agtoosa offboard` removes the managed blocks and the setting, and keeps your own text.

### What you see

A routine change ends with what changed and what was checked. A blocker and the decision it needs are shown at once,
a queued release is never called published, and commands and reasons are there when you ask (or up front in `guided` mode).
