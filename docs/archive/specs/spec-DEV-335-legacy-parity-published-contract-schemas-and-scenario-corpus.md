# DEV-335: Legacy parity: published contract schemas and scenario corpus

> **Cycle:** DEV-335  
> **Status:** ✅ Shipped  
> **Target version:** 0.0.7  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Track is product; the next free IDs were used, so this batch is DEV-325 and DEV-333..DEV-339 (IDs assigned by `agtoosa spec new`).
- Legacy source: [https://github.com/sky2464/AgToosa-legacy](https://github.com/sky2464/AgToosa-legacy) at v0.3.64 (Bash/PowerShell generator: `agtoosa.sh`, `lib/*.sh`, `template/Docs/`, `packs/`, `data/contracts/`).
- Already at parity: lifecycle commands, registry, catalog, tracker, interchange (BMAD/Kiro/OpenSpec/Spec Kit), evidence, policy, doctor, update/migrate, keep-awake, platform adapters, `agtoosa migrate legacy`.
- `project.dependencies = []` and the tier rules in `agtoosa/review/intelligence.py` bind every task; Tier 2 (`workflow/`) never imports Tier 1 (`cli/`).
- Adapter drift (5 files reported by `agtoosa parity`) is tracked separately as TASK-001, not in these specs.
- DEV-322 added `docs/schemas/graph.schema.json` and a small stdlib schema check inside `agtoosa/graph/export.py`. This story moves that check to `agtoosa/core/schema_check.py` so there is one validator.
- Capsules come from `agtoosa/workflow/handoff.py`, drift baselines and reports from `agtoosa/workflow/baseline.py`, loss reports from `agtoosa/workflow/interchange.py`. `agtoosa/workflow/spec_drift.py` is the spec gate and writes none of these files.
- Nothing writes proof-graph, scenario-run or product-truth files yet. DEV-336 adds those writers and validates them.
- `pyproject.toml` packages only `graph/web`, so the schemas and corpus must be added there.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- Schemas cover capsule, capsule-return, context-compilation, drift baseline/report, interchange manifest/loss report, proof-graph, scenario corpus/run, product-truth.
- Validation uses a small stdlib JSON-schema subset validator, no `jsonschema` dependency.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: Agtoosa publishes versioned JSON schemas for its exchange formats and ships a runnable scenario corpus, as legacy `data/contracts/` and `data/scenarios/` did.
- Success proof: `agtoosa contracts check` validates every emitted artifact against its schema and `python -m pytest tests/test_contracts.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa/core/contracts/` holds one `*-v1.schema.json` per format above, and an installed wheel contains them all.
- **AC-2**: Every existing command that writes a capsule, context compilation, drift baseline, drift report or interchange report validates it before writing. On a mismatch it writes nothing and fails with the schema path and the field.
- **AC-3**: `agtoosa contracts check [file]` validates any artifact and exits non-zero on failure. Files deeper than 64 levels or larger than 5 MB are refused.
- **AC-4**: `agtoosa/core/scenarios/corpus-v1.json` ports the legacy corpus including the lifecycle-compass and progress-continuation proofs, and passes its own schema.
- **AC-5**: `agtoosa-out/graph.json` (DEV-322) is still validated with the same results, now by the shared validator.

## 3. Tasks

- [x] **Task 1**: Do: move the DEV-322 schema check into core with depth and size limits, and make the graph export use it. Change only: `agtoosa/core/schema_check.py`, `agtoosa/graph/export.py`, `tests/test_contracts.py`. Leave alone: `project.dependencies` and the graph schema. Test: the existing export bundle tests plus depth and size limits. Done when: `python -m pytest tests/test_contracts.py tests/test_export_bundle.py -q` passes. (AC-3, AC-5)
- [x] **Task 2**: Do: add the schemas as package data. Change only: `agtoosa/core/contracts/`, `pyproject.toml`, `MANIFEST.in`, `scripts/agtoosa.spec`, `.github/workflows/ci.yml`, `.github/workflows/release-binaries.yml`, `tests/test_contracts.py`. Leave alone: artifact content; write each schema from what the emitter writes today. Test: one valid and one invalid sample per schema, and a wheel that contains them. Done when: `python -m pytest tests/test_contracts.py -q` passes. (AC-1)
- [x] **Task 3**: Do: add `agtoosa contracts check` with `--json`. Change only: `agtoosa/cli/contracts_cmd.py`, `agtoosa/cli/main.py`, `agtoosa/cli/help_cmd.py`, `agtoosa/workflow/command_log.py`, `agtoosa/workflow/doctor.py`, `docs/contracts.md`, `docs/doctor.md`, `tests/test_contracts.py`. Leave alone: other commands. Test: exit codes for a valid, an invalid and an unknown file. Done when: `python -m pytest tests/test_contracts.py -q` passes. (AC-3)
- [x] **Task 4**: Do: validate on write in the existing emitters. Change only: `agtoosa/workflow/handoff.py`, `agtoosa/workflow/baseline.py`, `agtoosa/workflow/interchange.py`, `agtoosa/workflow/context_evidence.py`, `agtoosa/core/context_compiler.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/cli/delivery_cmds.py`, `tests/test_contracts.py`. Leave alone: artifact content. Test: a corrupted artifact is refused and no file is left behind. Done when: `python -m pytest tests/test_contracts.py -q` passes. (AC-2)
- [x] **Task 5**: Do: port the scenario corpus and add the mapping row. Change only: `agtoosa/core/scenarios/corpus-v1.json`, `docs/legacy-migration.md`, `tests/test_contracts.py`. Leave alone: adapter scenario checks. Test: the corpus validates against its schema. Done when: `python -m pytest tests/test_contracts.py -q` passes. (AC-4)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| artifact file -> validator | DoS via deeply nested JSON | depth and size limits |
| artifact file -> command | Tampering with a saved artifact | schema check on read and write; content hashes stay with the capsule and evidence code |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- DEV-322 (portable graph outputs), for the schema check this story shares.

## Approval

- 2026-12-25: approved by Navid (spec 161fbb99f72b), recorded by an agent
- 2026-12-30: approved by Claude (spec 443f3db139c9), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: reuse the DEV-322 schema check instead of a second one, name the files that really write these formats, add the missing command task, and record the dependency. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-335` as the first step of the build.
- 2026-12-30: while building, by Claude. The schemas describe the files Agtoosa writes today, so a legacy artifact does not pass them. Two files that are written but were not listed got a schema too: the accepted result of `agtoosa import run` and the proposal of `agtoosa interchange import`. A context pack is Markdown, so its contract covers the record of what went in and out. The legacy proofs asked a person to collect output files by hand; their ported form names built-in checks. More files are named in the tasks: package configuration, the run log behind the Observability section, and docs.
