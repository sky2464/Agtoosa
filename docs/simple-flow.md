# The simple flow: plan, build, ship

Three steps and one entry point, installed as skills with `agtoosa skill install` (Claude Code shows each as a slash command).

| Skill | What it does | CLI underneath |
|---|---|---|
| `agtoosa` | Looks at the project and names the one next step | `next dry`, `hello` |
| `agtoosa-plan` | Request to approved spec; sets the project up the first time; quick bugs become tasks | `init`, `spec new/verify`, `task` |
| `agtoosa-build` | Builds one task, runs the test, ticks it, runs the architecture review | `build --done --test`, `review --strict`, `checkpoint` |
| `agtoosa-ship` | Readiness check, then release and retro | `ship --readiness`, `--release`, `ship retro` |

Review is a step inside build and the guard hooks, not a separate command. Approving a spec, confirming a checkpoint and deploying stay with a person; the skills say so and the CLI enforces it. The router (`agtoosa skill route "<phrase>"`) maps plain phrases such as "plan this", "build the next task", "ship it" or "what next" to these skills. The earlier `agtoosa-spec`, `agtoosa-review`, `agtoosa-explore`, `agtoosa-refactor` and `agtoosa-architecture` skills remain.
