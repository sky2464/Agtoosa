# `agtoosa doctor`

Diagnoses the install and project state. Every `warn` or `fail` carries a `fix`.

```
agtoosa doctor [--json] [--strict] [--migrate]
```

Exit code: 1 on any `fail` (and on `warn` with `--strict`), else 0. `--migrate` upgrades old state in place
(for example `policy.yml` v0 to v1, keeping a `.bak`) and refuses when any state file is from a newer AgToosa.

## JSON schema (`schema: 1`)

```json
{"schema": 1, "agtoosa_version": "x.y.z", "workspace": "/path",
 "checks": [{"id": "graph", "status": "ok|info|warn|fail", "message": "...", "fix": "command or empty"}],
 "summary": {"ok": 0, "info": 0, "warn": 0, "fail": 0}, "healthy": true}
```

Checks: `python`, `install` (PATH conflicts), `hooks`, `git_hooks`, `guard`, `graph` (staleness), `adapters`
(damaged or outdated rules block), `state` (graph schema and policy version), `writable`, `approval_key`,
`instructions`, `commands` (recorded commands whose last run ended in an error, from `.agtoosa/commands.jsonl`),
`setup` (the last `agtoosa setup` run did not finish),
`docs_case` (git tracks `Docs/`, which Linux and CI do not find as `docs/`),
`old_hooks` (hook commands an older AgToosa left in `.claude/settings.json`).

## Instruction file audit

`instructions` reads `CLAUDE.md`, `AGENTS.md`, the other agent rule files and `.claude/rules/`, and never changes them.
It warns about an `AGENTS.md` that an existing `CLAUDE.md` does not import, files over 200 lines, duplicate or
contradicting entries, `@` imports of missing files and backticked paths that do not exist. Contradictions are found
by wording (same subject, opposite polarity, or one key with two values), so paraphrases are missed.
