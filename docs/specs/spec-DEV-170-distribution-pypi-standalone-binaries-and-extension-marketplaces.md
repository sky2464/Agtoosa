# DEV-170: Distribution — PyPI, standalone binaries and extension marketplaces

> **Cycle:** DEV-170
> **Status:** Backlog (owner-gated: PyPI, binaries and marketplaces are parked; Tasks 1.1 to 1.4 are built, Task 1.5 waits for the owner; spec approvals are local signed records that CI cannot verify)  
> **Type:** story

---

## 1. Goal Contract

- Outcome: Agtoosa can be installed from a published PyPI release, verified standalone binaries, and VS Code/Open VSX extensions through repeatable tag-triggered workflows; external publishing steps remain explicitly owner-gated.
- Success proof: tag-triggered release workflow tests, marketplace workflow tests, version-parity tests, and `docs/releasing.md` pass; once the owner configures credentials and pushes a tag, `pyproject.toml`, `CHANGELOG.md`, GitHub Release assets and published marketplace pages match the tested contract.

## 2. Acceptance Criteria

- **AC-1**: Tag verification — `.github/workflows/release-binaries.yml` MUST compare a `vX.Y.Z` tag against `pyproject.toml` and `agtoosa.__version__` before publishing; a mismatch exits non-zero and publishes no artifact.
- **AC-2**: Release assets — a tag run MUST produce a twine-checked and smoke-installed wheel and sdist, build and smoke-run four binaries (macOS arm64, macOS x86_64, Linux x86_64, Windows x86_64), and attach archives, `.sha256` files and `Formula/agtoosa.rb` generated from the actual checksums to the GitHub Release.
- **AC-3**: PyPI publishing — the release workflow MUST publish with PyPI trusted publishing in the `pypi` environment only on a tag push; a `workflow_dispatch` run MUST NOT publish.
- **AC-4**: Extension marketplaces — `.github/workflows/marketplace-release.yml` MUST publish the built VSIX to VS Code Marketplace and Open VSX when credentials are configured, and MUST report a skipped or unsupported outcome without claiming success when a token is missing.
- **AC-5**: Release documentation and version alignment — `docs/releasing.md` MUST document one-time PyPI setup, tag cutting and unsupported surfaces, and tests MUST keep version strings aligned across `pyproject.toml`, `agtoosa/__init__.py`, the MCP server and `extension/package.json`.

## 3. Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Release workflow and PyPI trusted publishing | Spoofing / Tampering | OpenID Connect trusted publishing is bound to the repository, workflow and `pypi` environment; the tag/version check runs before publish; no long-lived PyPI token is stored in the repo. |
| Marketplace credentials | Information disclosure | VS Code and Open VSX tokens come from GitHub secrets; missing tokens skip publishing and report an unsupported outcome without exposing credentials. |
| Release pipeline / registries | Denial of service | The tag workflow validates the version and builds artifacts before upload, and a marketplace publish failure does not block the wheel, binaries or GitHub Release assets. |
| GitHub Release assets | Tampering / Repudiation | `.sha256` files and the formula recipe are generated from the built artifacts and attached to the release; workflow logs record the commands and publish outcomes without secrets. |
| `workflow_dispatch` input | Elevation of privilege | Manual dispatch runs verification only and MUST NOT publish or mutate marketplace listings. |

Release workflows write version-check results, artifact names, checksums and publish/skip status to the GitHub Actions log; they do not log tokens or secret values.

## 4. Tasks

- [x] **Task 1.1**: Audit `.github/workflows/release-binaries.yml` against AC-1 to AC-3; close gaps in tag/version checks, manual-run no-publish behavior, wheel smoke install, binary smoke runs or release asset attachment.
- [x] **Task 1.2**: Audit `.github/workflows/marketplace-release.yml` against AC-4; make missing-token outcomes explicit and cover token-gated publishing with tests.
- [x] **Task 1.3**: Update `tests/test_release_workflow.py` for AC-1 to AC-5: version mismatch, manual-run no publish, release asset list, marketplace token guards and version parity.
- [x] **Task 1.4**: Update `docs/releasing.md` and README install paths to match verified workflows and list owner-gated steps for PyPI, VS Code and Open VSX.
- [ ] **Task 1.5 (owner-gated)**: After the owner configures PyPI trusted publishing and marketplace tokens and pushes a release tag, verify published artifacts and record evidence for AC-1 to AC-4.

## Approval

- 2026-12-18: approved by Navid (spec 597b24a231e9)

## Evidence

- 2026-12-18 Task 1.1: `python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
