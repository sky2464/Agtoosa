# DEV-339: Legacy parity: distribution and install experience

> **Cycle:** DEV-339  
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
- `.github/workflows/release-binaries.yml` already builds and attaches the wheel, sdist, four binaries, the VSIX and checksums, fails when one is missing, and generates the formula with `scripts/generate_homebrew_formula.py`. This story extends those two files; it adds no second release workflow or script.
- The README already shows the explainer GIF and workflow images from `docs/assets/`. It does not link the legacy repository, and the GIF is not a release asset.
- The formula can only be updated after a release exists, because it holds that release's checksums. It therefore names the latest release, which may be one behind `pyproject.toml`.
- Updating the public tap needs Navid's approval each time. Agtoosa is not published to PyPI or extension marketplaces.

### Asked and answered

- **Q1**: How should the legacy gaps be split into specs? — **Answer:** One spec per category (8 specs; adapter drift becomes a small task).
- **Q2**: What should 'match legacy' mean in the criteria? — **Answer:** Python-native equivalent: same capability through the `agtoosa` CLI, stdlib only, no shell ports.

### Assumptions

- The tap keeps `agtoosa-legacy` as a separate formula; the main formula points at this repo.
- Legacy flag and file names are not kept as aliases; `docs/legacy-migration.md` gains a mapping row instead.
- Every new command supports `--json` and runs offline unless a flag says otherwise.

## 1. Goal Contract

- Outcome: Agtoosa installs as easily as legacy: Homebrew tap, release assets including the demo GIF, and a README that shows the workflow in action.
- Success proof: a macOS CI job installs the committed formula and prints the latest released version, and `python -m pytest tests/test_distribution.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: `Formula/agtoosa.rb` installs the latest tagged release with a pinned SHA-256 per platform, and `scripts/generate_homebrew_formula.py` refuses to write a formula with a missing checksum.
- **AC-2**: Each release attaches the wheel, sdist, `.vsix` and the demo GIF; the release job and a checklist test fail if any is missing.
- **AC-3**: README shows the workflow diagram and demo GIF, and contains a link to the legacy repo for existing users.
- **AC-4**: The version is the same in `pyproject.toml`, `agtoosa/__init__.py`, the MCP server, `extension/package.json` and the plugin manifests. The formula's version is never newer than it.
- **AC-5**: A CI job on macOS installs the committed formula with `brew` and runs `agtoosa version`.

## 3. Tasks

- [ ] **Task 1**: Do: refuse missing checksums in the generator and test version alignment. Change only: `scripts/generate_homebrew_formula.py`, `Formula/agtoosa.rb`, `tests/test_distribution.py`. Leave alone: `project.dependencies` and the public tap. Test: missing hash, and a formula newer than the package. Done when: `python -m pytest tests/test_distribution.py -q` passes. (AC-1, AC-4)
- [ ] **Task 2**: Do: attach the demo GIF and require it. Change only: `.github/workflows/release-binaries.yml`, `docs/releasing.md`, `RELEASING.md`, `tests/test_distribution.py`, `tests/test_release_workflow.py`. Leave alone: the tag and version checks. Test: the checklist test reads the workflow's list of required assets. Done when: `python -m pytest tests/test_distribution.py -q` passes. (AC-2)
- [ ] **Task 3**: Do: add the Homebrew install job, run when the formula changes and on a manual run. Change only: `.github/workflows/homebrew.yml`, `tests/test_distribution.py`. Leave alone: the required checks of other pull requests. Test: the job installs from the committed formula in a local tap. Done when: the job is green. (AC-5)
- [ ] **Task 4**: Do: link the legacy repository in the README. Change only: `README.md`, `docs/legacy-migration.md`, `tests/test_distribution.py`. Leave alone: the images that are already there. Test: the README names the diagram, the GIF and the legacy link. Done when: `python -m pytest tests/test_distribution.py -q` passes. (AC-3)

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| formula -> release tarball | Tampering | pinned SHA-256 in the formula |
| all boundaries | Spoofing | not applicable beyond rows above: no identities or auth are added |
| all boundaries | Repudiation | structured run log with engine version and inputs hash |
| all boundaries | Information disclosure | secret redaction via `agtoosa/core/security.py` and workspace-boundary checks |
| all boundaries | Denial of service | size and timeout limits on every read |
| all boundaries | Elevation of privilege | not applicable: runs as the invoking user, no shell=True, no setuid |

## Observability

- Each command logs one structured line (command, story, status, duration_ms), never content or secrets; failures show in `agtoosa doctor`.

## 4. Dependencies

- DEV-325 (install matrix).
- DEV-323 (plugin manifests).

## Approval

- 2026-12-25: approved by Navid (spec 578a573c4d25), recorded by an agent
- 2026-12-30: approved by Claude (spec e23a29d95137), recorded by an agent

## Amendments

- 2026-12-30: checked against the code after DEV-320 to DEV-324 and DEV-341: extend the release workflow and formula script that already exist, let the formula follow the latest release, and add the Homebrew job the success proof needs. Status is Planned until the build starts, because the drift gate blocks a build-ready spec that has no tests yet. Run `agtoosa spec approve DEV-339` as the first step of the build.
