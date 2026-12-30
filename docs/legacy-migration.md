# Legacy migration (`agtoosa migrate`)

`agtoosa migrate legacy` plans, and with `--apply` performs, a reversible move of an older AgToosa layout into the current one.

| Legacy | Becomes |
|---|---|
| `Docs/Master-Plan.md` | `docs/Master-Plan.md` |
| `Docs/archived/spec-DEV-*.md` | `docs/specs/` |
| `Docs/archived/testplans/AgToosa_TestPlan-*.md` | `docs/specs/testplans/` |
| `Docs/Context/**` | `docs/context/` |
| `Docs/agtoosa-*.sh` | `docs/tools/` |
| other `Docs/AgToosa_*.md` and `Docs/` workflow files (including `Docs/AgToosa_Spec.md`) | `docs/legacy/` |
| platform `agtoosa-*` command files in `.claude`, `.cursor`, `.gemini`, `.github/prompts`, `.windsurf/workflows`, `.codex` | `<platform>/legacy-agtoosa/` |
| root `CLAUDE.md` / `AGENTS.md` | user text kept; the AgToosa adapter rules block is appended |

## Legacy features and where they are now

Nothing here is moved by `agtoosa migrate`: these files lived in the AgToosa-legacy repository, not in projects. The legacy names are not kept as aliases.

| Legacy | Now |
|---|---|
| `data/contracts/*-v1.schema.json` | `agtoosa/core/contracts/`, checked with `agtoosa contracts check`. The schemas describe the current files, so a legacy artifact does not pass them; see `docs/contracts.md` |
| `data/scenarios/corpus-v1.json` and its two proof files | `agtoosa/core/scenarios/corpus-v1.json`, one file. Checks name built-in behaviour instead of artifacts a person collects by hand |

## How a migration behaves

Both `Docs/` and `docs/` source roots are recognised; destinations use the lowercase `docs/` layout. Paths that resolve outside the workspace root are refused.

* Default is a dry run listing every operation. Nothing changes until `--apply`.
* Every apply is a transaction in `.agtoosa/migrations/<id>/` (`backup/` plus `manifest.json`).
* `agtoosa migrate revert <id>` restores the tree byte for byte, including removing directories the migration created.
  It refuses if migrated files were edited since, unless `--force`.
* `agtoosa migrate list` shows recorded migrations.

Verified against a fixture built from the AgToosa-legacy template layout in `tests/test_platform_tools.py`; the four external legacy projects were outside this workspace.

Verification command: `.venv/bin/python -m pytest tests/test_platform_tools.py -q`.
