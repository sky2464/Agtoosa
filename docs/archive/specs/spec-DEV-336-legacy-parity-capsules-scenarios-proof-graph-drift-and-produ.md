# DEV-336: Legacy parity: capsules, scenarios, proof graph, drift and product truth

> **Cycle:** DEV-336  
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
- `agtoosa handoff DEV-n` builds a capsule and `agtoosa import check` and `run` verify a returned result (DEV-235). The `capsule` commands wrap these; they do not add a second format.
- `agtoosa baseline freeze` and `agtoosa drift assess` exist (DEV-239) and compare file hashes read from disk. `agtoosa/workflow/spec_drift.py` is a different gate and is not touched.
- Criterion evidence is in `agtoosa/core/evidence.py`, with SHA-256 hashes of its input files.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- Product-truth claims live in `docs/product-truth.json`: each claim names a symbol or file and the hash it was checked against.
- Providers are Python entry points in-package (`local-hash` proof, `git-inventory` drift); no plugin loading from outside the package.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: The legacy engine features that are partial or missing in Agtoosa work as CLI commands: capsule pack/return/verify with exporters, scenario run/verify, proof-graph verify, pluggable drift providers and product-truth checks.
- Success proof: `python -m pytest tests/test_capsule_proof_drift.py -q` passes and each command round-trips on a fixture repo.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa capsule pack|return|verify DEV-n` builds a self-contained execution capsule, accepts a returned capsule and verifies its hashes; exporters exist for markdown and json. A changed capsule or result is refused.
- **AC-2**: `agtoosa scenario run|verify` runs the corpus against the workspace and writes a scenario-run report.
- **AC-3**: `agtoosa proof verify` rebuilds the proof graph with the `local-hash` provider and fails on any hash mismatch.
- **AC-4**: `agtoosa drift assess --provider git-inventory` writes a drift report against a stored baseline. Without `--provider`, the command works as before.
- **AC-5**: `agtoosa product-truth check` validates product-truth claims against the code graph and fails on a stale claim.
- **AC-6**: Every file these commands write passes its DEV-335 schema before it is written.

## 3. Tasks

- [x] **Task 1**: Do: add capsule pack, return and verify on top of the handoff functions, with the two exporters. Change only: `agtoosa/workflow/handoff.py`, `agtoosa/workflow/capsule_export.py`, `agtoosa/core/contracts/capsule-accepted-v1.schema.json`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/cli/main.py`, `agtoosa/cli/help_cmd.py`, `docs/delivery.md`, `tests/test_capsule_proof_drift.py`. Leave alone: the DEV-235 import gate and the `handoff` and `import` commands. Test: round trip, tampered capsule, out-of-scope result. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes. (AC-1, AC-6)
- [x] **Task 2**: Do: add scenario run and verify; run only the checks the corpus names, never shell text from it. Change only: `agtoosa/workflow/scenario_run.py`, `agtoosa/core/scenarios/corpus-v1.json`, `agtoosa/core/contracts/scenario-corpus-v1.schema.json`, `agtoosa/cli/proof_cmds.py`, `agtoosa/cli/main.py`, `tests/test_capsule_proof_drift.py`. Leave alone: the adapter scenario matrix. Test: fixture corpus with one failing scenario. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes. (AC-2, AC-6)
- [x] **Task 3**: Do: add proof verify. Change only: `agtoosa/workflow/proof_graph.py`, `agtoosa/cli/proof_cmds.py`, `agtoosa/cli/main.py`, `tests/test_capsule_proof_drift.py`. Leave alone: the evidence ledger format. Test: a changed evidence input fails. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes. (AC-3, AC-6)
- [x] **Task 4**: Do: add the drift provider choice. Change only: `agtoosa/workflow/drift_providers.py`, `agtoosa/workflow/baseline.py`, `agtoosa/core/contracts/drift-report-v1.schema.json`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/cli/main.py`, `tests/test_capsule_proof_drift.py`. Leave alone: the rigor suggestion. Test: added, removed and changed files, and the old default. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes. (AC-4, AC-6)
- [x] **Task 5**: Do: add the product-truth check and the mapping rows. Change only: `agtoosa/workflow/product_truth.py`, `agtoosa/cli/proof_cmds.py`, `agtoosa/cli/main.py`, `agtoosa/cli/contracts_cmd.py`, `docs/product-truth.json`, `docs/legacy-migration.md`, `docs/contracts.md`, `docs/proof-commands.md`, `tests/test_capsule_proof_drift.py`. Leave alone: the benchmark claims ledger. Test: a claim about a removed symbol fails. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes. (AC-5, AC-6)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| returned capsule -> workspace | Tampering by the returning agent | hash chain verified before import, refuse mismatch |
| capsule export | Information disclosure | secrets redacted before pack |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- DEV-335 (contract schemas and scenario corpus).
- DEV-235 (handoff capsules and import gate).
- DEV-239 (frozen baseline and drift).

## Approval

- 2026-12-25: approved by Navid (spec fa75c4f9f390), recorded by an agent
- 2026-12-30: approved by Navid (spec 183d67b37927), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: build on the handoff, import and drift commands that already exist, point drift at the right module, split proof and drift into two tasks, and record the dependencies. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-336` as the first step of the build.
- 2026-12-30 (during the build): the tasks now name every changed file. Choices made while building: `agtoosa product-truth accept` was added, because a stale claim needs a way to be confirmed; accepted results keep their SHA-256, so a later change is found; the corpus got a `skill-says` check, so it proves that the next skill does the step instead of only showing it; a capsule that would hold a credential is refused instead of redacted, because a redacted work order cannot be verified. Hashes show that something changed, not who changed it.
