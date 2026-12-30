# DEV-333: Legacy parity: full official packs and pack validation

> **Cycle:** DEV-333  
> **Status:** Build-ready  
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
- The five packs already exist as one `SKILL.md` each, inline in `agtoosa/workflow/official_packs.py`, plus the preset `web-stack`. `registry install` needs `--yes`, checks a SHA-256 and refuses paths outside the pack.
- `render_problems` requires front matter in every `.md` file of a pack, and `registry` has the actions list, search, show and install, but no validate.
- `pyproject.toml` packages only `graph/web`, so new data files must be added there or an installed copy will miss them.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- Pack content moves from inline strings in `official_packs.py` to data files under `agtoosa/workflow/packs/`, bundled as package data.
- Extensions ported: `ext-ml-pipeline`, `ext-react-native`, `preset-fullstack-ml`.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: Official packs carry the same depth as legacy (docs, examples, compatibility, maintenance, manifest) and include the three legacy extensions.
- Success proof: `agtoosa registry install api --yes` writes the full pack and `python -m pytest tests/test_official_packs.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: Each of api, infra, react, security, web ships `manifest.json`, `SKILL.md`, `EXAMPLES.md`, `COMPATIBILITY.md` and `MAINTENANCE.md`, and `agtoosa registry install <name> --yes` writes all five.
- **AC-2**: `ext-ml-pipeline`, `ext-react-native` and `preset-fullstack-ml` install through `agtoosa registry install <name> --yes`, which writes every file their manifests list.
- **AC-3**: `agtoosa registry validate` checks every manifest (schema, file list, version) and exits non-zero on any missing or extra file.
- **AC-4**: Installing a pack never writes outside the workspace; a traversal path in a manifest is refused.
- **AC-5**: The packs load from an installed wheel, not only from a source checkout.

## 3. Tasks

- [x] **Task 1**: Do: move pack content to data files, load them, and port the legacy pack docs. Change only: `agtoosa/workflow/official_packs.py`, `agtoosa/workflow/packs/`, `pyproject.toml`, `MANIFEST.in`, `scripts/agtoosa.spec`, `.github/workflows/pytest.yml`, `tests/test_official_packs.py`, `tests/test_delivery.py`. Leave alone: `project.dependencies` and the `web-stack` preset's behaviour. Test: each pack installs its five files, and a wheel built in a temp folder contains them. Done when: `python -m pytest tests/test_official_packs.py -q` passes. (AC-1, AC-5)
- [x] **Task 2**: Do: port the two extensions and the preset. Change only: `agtoosa/workflow/packs/`, `tests/test_official_packs.py`. Leave alone: existing pack names. Test: install of each; the preset also installs what it includes. Done when: `python -m pytest tests/test_official_packs.py -q` passes. (AC-2)
- [x] **Task 3**: Do: add `registry validate` with path containment and the `--json` output. Change only: `agtoosa/workflow/registry.py`, `agtoosa/cli/delivery_cmds.py`, `agtoosa/cli/main.py`, `tests/test_registry_validate.py`. Leave alone: online index code. Test: missing file, extra file, bad version and traversal cases fail. Done when: `python -m pytest tests/test_registry_validate.py -q` passes. (AC-3, AC-4)
- [x] **Task 4**: Do: add the pack rows to the legacy mapping. Change only: `docs/legacy-migration.md`, `docs/delivery.md`. Leave alone: `docs/registry-pack-authoring.md`. Test: `agtoosa registry list` names every pack in the table. Done when: `python -m pytest tests/test_official_packs.py -q` passes. (AC-2)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| pack manifest -> filesystem | Tampering via `../` paths | resolve and refuse paths outside the workspace |
| third-party pack content | Information disclosure in examples | redaction scan on validate |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- None.

## Approval

- 2026-12-25: approved by Navid (spec 7e182c08acfd), recorded by an agent
- 2026-12-30: approved by Claude (spec 20ba35e92eaf), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: name the command file that holds the registry commands, add packaging of the data files, and add the mapping row. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-333` as the first step of the build.
- 2026-12-30: built. The standalone binary (`scripts/agtoosa.spec`) and the sdist also carry the packs, and the test jobs install setuptools so the wheel test runs instead of being skipped.
- 2026-12-30: the legacy repository held only catalog entries for `ext-ml-pipeline`, `ext-react-native` and `preset-fullstack-ml`; their files lived in repositories that are not available. Their content is therefore written new from the catalog summaries, not copied.
- 2026-12-30: `web-stack` keeps the same content and checksum. The five older packs move to 1.1.0. `registry validate` reports its result as text or `--json`; it writes no separate log line and adds no `agtoosa doctor` check.
