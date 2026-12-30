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

Both `Docs/` and `docs/` source roots are recognised; destinations use the lowercase `docs/` layout. Paths that resolve outside the workspace root are refused.

* Default is a dry run listing every operation. Nothing changes until `--apply`.
* Every apply is a transaction in `.agtoosa/migrations/<id>/` (`backup/` plus `manifest.json`).
* `agtoosa migrate revert <id>` restores the tree byte for byte, including removing directories the migration created.
  It refuses if migrated files were edited since, unless `--force`.
* `agtoosa migrate list` shows recorded migrations.

## Generator options

What the options of the old `agtoosa.sh` generator became. The old names are not kept as aliases.

| Legacy option | Now |
|---|---|
| `--route-hint` | `agtoosa next --hint` |
| `--status-line` | `agtoosa live-status --line` |
| `--transaction-status` | `agtoosa setup transaction status` |
| `--transaction-recover` | `agtoosa setup transaction recover <id>` |
| `--only`, `--clean`, `--reinstall` | `agtoosa setup --only <part> --clean` |
| `--list-template-files` | `agtoosa scaffold patterns` |
| `--allow-unverified` | `agtoosa update --allow-unverified` |
| `--accept-breaking` | `agtoosa update --accept-breaking` |
| `--projects` | `agtoosa workspace list` |
| `--sync-test-copy` | dropped; it was a test helper of the generator |

Verified against a fixture built from the AgToosa-legacy template layout in `tests/test_platform_tools.py`; the four external legacy projects were outside this workspace.

Verification command: `.venv/bin/python -m pytest tests/test_platform_tools.py -q`.
