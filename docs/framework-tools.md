# Framework tools

All offline. Each command is optional.

| Command | Story | Purpose |
|---|---|---|
| `agtoosa keep-awake -- CMD` | DEV-196 | Wrap a long run in `caffeinate` (macOS) or `systemd-inhibit` (Linux, only if it works here). Otherwise runs unchanged |
| `agtoosa sandbox -- CMD` | DEV-186 | Run with a throwaway `HOME`/`XDG_*` and credential variables removed; the directory is deleted afterwards |
| `agtoosa doctor --migrate` | DEV-187 | Migrate state (policy, plan, maintainer state), refusing state from a newer AgToosa, then run the health check |
| `agtoosa stack` | DEV-193 | Mixed lockfiles, `packageManager` mismatch, missing lockfiles, workspace notes at the repository root (move to `docs/notes/`) |
| `agtoosa arch-map init [--update] / check` | DEV-194 | `docs/architecture-map.md` must list every module; run `init --update` after adding or removing one |
| `agtoosa typecheck [files]` | DEV-195 | Off by default. Enable in `.agtoosa/typecheck.json`: `{"enabled": true, "command": ["tool", "--check"]}` (a list, never a shell string) |
| `agtoosa addons NAME` | DEV-191 | `.agtoosa/addons.json` `{"addons": {"jira": {"when": ["sync"]}}}`: only matching add-ons load |
| `agtoosa parity` | DEV-192 | The managed rules block must be identical in every installed adapter file |
| `agtoosa integrity --since REF` | DEV-189 | Stories that left the Master-Plan since REF without a Done spec |
| `agtoosa economics report` | DEV-183 | Now includes cost by model |
