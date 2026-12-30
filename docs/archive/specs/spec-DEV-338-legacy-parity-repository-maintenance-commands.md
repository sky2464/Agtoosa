# DEV-338: Legacy parity: repository maintenance commands

> **Cycle:** DEV-338  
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
- `agtoosa maintainer validate` and `plan` exist (DEV-251) in `agtoosa/cli/ops_cmds.py`; the parser is in `agtoosa/cli/main.py`.
- `agtoosa/security/safe_git.py` protects git clones. GitHub calls go through the injectable `gh` runner used by `agtoosa/workflow/issue_sync.py` (DEV-303), so these commands use that pattern.
- The launch checklist comes from DEV-334.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- GitHub access goes through the `gh` CLI with an injectable runner, as issue sync does; no token handling in Agtoosa.
- Every write command is dry-run by default and needs `--apply`.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: Legacy maintainer scripts become `agtoosa maintainer` subcommands: GitHub label sync, GitHub surface audit, stale branch cleanup, launch-readiness check and the Cursor intake fixture.
- Success proof: `python -m pytest tests/test_maintainer_cmds.py -q` passes with `gh` stubbed.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa maintainer labels [--apply]` compares the repository's labels with `docs/github-labels.json` and, with `--apply`, creates and updates them. It never deletes a label.
- **AC-2**: `agtoosa maintainer surface-audit` compares repo settings with `docs/github-surface-manifest.json` and exits non-zero on drift. It changes nothing.
- **AC-3**: `agtoosa maintainer branches [--days N] [--apply]` lists merged branches older than N days (default 30) and deletes them only with `--apply`, never the default branch or a protected one.
- **AC-4**: `agtoosa maintainer readiness` runs the launch-readiness checks from DEV-334.
- **AC-5**: The Cursor intake fixture lives in `tests/fixtures/cursor_intake/` and a test that installs the adapter into it passes.

## 3. Tasks

- [x] **Task 1**: Do: add labels and the surface audit. Change only: `agtoosa/workflow/repo_upkeep.py`, `agtoosa/cli/ops_cmds.py`, `agtoosa/cli/main.py`, `docs/github-labels.json`, `docs/github-surface-manifest.json`, `tests/test_maintainer_cmds.py`. Leave alone: tracker sync and `maintainer plan`. Test: stubbed gh; dry run writes nothing; the drift case fails. Done when: `python -m pytest tests/test_maintainer_cmds.py -q` passes. (AC-1, AC-2)
- [x] **Task 2**: Do: add branch cleanup. Change only: `agtoosa/workflow/repo_upkeep.py`, `agtoosa/cli/ops_cmds.py`, `agtoosa/cli/main.py`, `tests/test_maintainer_cmds.py`. Leave alone: local branches. Test: default, protected, unmerged and recent branches are never deleted, and a branch name starting with a dash is refused. Done when: `python -m pytest tests/test_maintainer_cmds.py -q` passes. (AC-3)
- [x] **Task 3**: Do: add readiness, the Cursor fixture and the mapping rows. Change only: `agtoosa/cli/ops_cmds.py`, `agtoosa/cli/main.py`, `docs/legacy-migration.md`, `docs/operations.md`, `docs/guides/network-matrix.md`, `docs/architecture-map.md`, `tests/fixtures/cursor_intake/`, `tests/test_maintainer_cmds.py`. Leave alone: the DEV-334 checklist itself. Test: the exit code matches `agtoosa ship all --readiness`. Done when: `python -m pytest tests/test_maintainer_cmds.py -q` passes. (AC-4, AC-5)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| agtoosa -> gh CLI | Elevation via argument injection | argv list only, no shell, branch names validated |
| branch deletion | Tampering / data loss | dry-run default, default and protected branches refused |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- DEV-334 (launch-readiness checklist).
- DEV-303 (the `gh` runner pattern).

## Approval

- 2026-12-25: approved by Navid (spec 9a149bcf1c41), recorded by an agent
- 2026-12-30: approved by Claude (spec 6cab26b89fce), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: name the parser file and the gh pattern already in use, give readiness and the fixture their own criteria, and record the dependencies. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-338` as the first step of the build.
- 2026-12-30: at the start of the build, named the documentation files. "Merged" means merged through a pull request with no commit since, because squash merges leave no trace in the branch and an empty new branch looks merged to Git. The criteria did not change.
