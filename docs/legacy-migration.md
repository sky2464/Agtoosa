# Legacy migration (`agtoosa migrate`)

The older generator is kept at [AgToosa-legacy](https://github.com/sky2464/AgToosa-legacy).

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
| `bootstrap.sh --ref`, `bootstrap.ps1 -Ref` | `install.sh --ref vX.Y.Z`, `install.ps1 -Ref vX.Y.Z` ([install guide](install.md)); the old names pass the ref on |
| the Homebrew formula `agtoosa` from the legacy generator | `agtoosa` now installs this project; the generator is a separate formula, `agtoosa-legacy` |

## Legacy features and where they are now

Nothing here is moved by `agtoosa migrate`: these files lived in the AgToosa-legacy repository, not in projects. The legacy names are not kept as aliases.

| Legacy | Now |
|---|---|
| `data/contracts/*-v1.schema.json` | `agtoosa/core/contracts/`, checked with `agtoosa contracts check`. The schemas describe the current files, so a legacy artifact does not pass them; see `docs/contracts.md` |
| `data/scenarios/corpus-v1.json` and its two proof files | `agtoosa/core/scenarios/corpus-v1.json`, one file. Checks name built-in behaviour instead of artifacts a person collects by hand |
| Execution capsules (`capsule-return-v1`, capsule exporters) | `agtoosa capsule pack\|return\|verify DEV-n`, JSON or Markdown |
| Scenario conformance runs | `agtoosa scenario run\|verify` |
| Proof graph with the `local-hash` provider | `agtoosa proof verify DEV-n` |
| Drift report with the `git-inventory` provider | `agtoosa drift assess --provider git-inventory`. Rigor is `light`, `normal` or `deep` (legacy: `light`, `standard`, `elevated`) |
| `data/contracts/product-truth-v1.json` | `docs/product-truth.json` with `agtoosa product-truth check`. Claims point at files and symbols; the legacy command inventory is not carried over |

## How a migration behaves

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

## Packs

The older generator's packs are official packs here, under shorter names. `agtoosa migrate legacy` does not install them; run `agtoosa registry install NAME --yes`.

| Legacy pack | Official pack |
|---|---|
| `official-api` | `api` |
| `official-infra` | `infra` |
| `official-react` | `react` |
| `official-security` | `security` |
| `official-web` | `web` |
| `ext-ml-pipeline` | `ext-ml-pipeline` |
| `ext-react-native` | `ext-react-native` |
| `preset-fullstack-ml` | `preset-fullstack-ml` |

The older catalog only listed the last three and linked to files kept elsewhere, so their content here is new. `web-stack` is a preset the older generator did not have. `bash agtoosa.sh --registry install` becomes `agtoosa registry install`.

## Verification

Verified against a fixture built from the AgToosa-legacy template layout in `tests/test_platform_tools.py`; the four external legacy projects were outside this workspace.

Verification command: `.venv/bin/python -m pytest tests/test_platform_tools.py -q`.

## Where the legacy guides went (DEV-334)

| Legacy | Now |
|---|---|
| `AgToosa_CrossModelReview.md`, `/agtoosa-review cross-model` | `agtoosa review --cross-model` prints the prompt; `--result FILE` records the reply |
| `AgToosa_Specialists.md` | `agtoosa roles specialists` |
| `check-launch-readiness.sh`, `AgToosa_Readiness.md` | `agtoosa ship all --readiness` for the project, `agtoosa ship DEV-n --readiness` for a story |
| `AgToosa_MetricsKit.md` | [metrics kit](guides/metrics-kit.md) |
| `AgToosa_Network_Matrix.md` | [network matrix](guides/network-matrix.md) |
| `AgToosa_Behavioral_Conformance.md` | [behavioral conformance](guides/behavioral-conformance.md) and `agtoosa adapters` |
| `AgToosa_CaseStudy.template.md` | [case study template](guides/case-study-template.md) |
| `AgToosa_Team_Trust_Roadmap.md` | [trust for teams](guides/team-trust-roadmap.md) |

The launch check does not fetch public URLs, so `--mode public` has no replacement.

## Where the maintainer scripts went (DEV-338)

| Legacy | Now |
|---|---|
| `scripts/github-labels-sync.sh` | `agtoosa maintainer labels [--apply]` with `docs/github-labels.json` |
| `scripts/github-surface-audit.sh` | `agtoosa maintainer surface-audit` with `docs/github-surface-manifest.json` |
| `scripts/cleanup-github-branches.sh` | `agtoosa maintainer branches [--days N] [--apply]`; it looks at merged branches instead of a name prefix and never closes a pull request |
| `scripts/check-launch-readiness.sh` | `agtoosa maintainer readiness` |
| `scripts/cursor-intake-fixture.sh` | `tests/fixtures/cursor_intake/` and its test |
