# Legacy migration (`agtoosa migrate`)

`agtoosa migrate legacy` plans, and with `--apply` performs, a reversible move of an older AgToosa layout into the current one.

| Legacy | Becomes |
|---|---|
| `Docs/AgToosa_*Plan*.md` | `docs/Master-Plan.md` |
| `Docs/AgToosa_*Spec*.md` | `docs/specs/` |
| other `Docs/AgToosa_*.md` | `docs/legacy/` |
| `.claude/commands/agtoosa-*.md` | `.claude/commands/legacy-agtoosa/` |
| (new) | adapter rules block in `CLAUDE.md` / `AGENTS.md` |

* Default is a dry run listing every operation. Nothing changes until `--apply`.
* Every apply is a transaction in `.agtoosa/migrations/<id>/` (`backup/` plus `manifest.json`).
* `agtoosa migrate revert <id>` restores the tree byte for byte, including removing directories the migration created.
  It refuses if migrated files were edited since, unless `--force`.
* `agtoosa migrate list` shows recorded migrations.

**Honest limitation:** the layout above is inferred from the legacy naming convention. The four real legacy projects were not
available when this was built, so the mapping is verified only against synthetic fixtures. Always read the dry run first.
