# DEV-170: Distribution — standalone binaries on GitHub Releases

> **Cycle:** DEV-170
> **Status:** ✅ Done (shipped 2026-12-24)  
> **Type:** story

---

## 1. Goal Contract

- Outcome: Agtoosa can be installed from a GitHub Release wheel, verified standalone binaries and a VSIX editor extension, all built by one repeatable tag-triggered workflow; pushing the tag stays owner-gated.
- Success proof: tag-triggered release workflow tests, version-parity tests and `docs/releasing.md` checks pass; after the owner pushes a tag, `pyproject.toml`, `CHANGELOG.md` and the GitHub Release assets match the tested contract.

## 2. Acceptance Criteria

- **AC-1**: Tag verification — `.github/workflows/release-binaries.yml` MUST compare a `vX.Y.Z` tag against `pyproject.toml` and `agtoosa.__version__` before publishing; a mismatch exits non-zero and publishes no artifact.
- **AC-2**: Release assets — a tag run MUST produce a twine-checked and smoke-installed wheel and sdist, build and smoke-run four binaries (macOS arm64, macOS x86_64, Linux x86_64, Windows x86_64), and attach archives, `.sha256` files and `Formula/agtoosa.rb` generated from the actual checksums to the GitHub Release.
- **AC-3**: No package registry — the release workflow MUST NOT publish to PyPI or any other package registry, and MUST create the GitHub Release only on a tag push; a `workflow_dispatch` run MUST NOT publish.
- **AC-4**: Editor extension — a tag run MUST build the VSIX and attach it with its `.sha256` file to the GitHub Release, and no workflow may publish it to an extension marketplace.
- **AC-5**: Release documentation and version alignment — `docs/releasing.md` MUST document tag cutting and unsupported surfaces, and tests MUST keep version strings aligned across `pyproject.toml`, `agtoosa/__init__.py`, the MCP server and `extension/package.json`.

## 3. Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Release workflow | Spoofing / Tampering | Only a tag push can create a release, the tag/version check runs first, and no registry token or OpenID Connect publishing permission exists. |
| Release credentials | Information disclosure | The workflow uses only its built-in token; no registry or marketplace token is stored or read. |
| Release pipeline | Denial of service | The tag workflow validates the version and builds every artifact before upload, and no outside registry can block the GitHub Release. |
| GitHub Release assets | Tampering / Repudiation | `.sha256` files and the formula recipe are generated from the built artifacts and attached to the release; workflow logs record the commands and publish outcomes without secrets. |
| `workflow_dispatch` input | Elevation of privilege | Manual dispatch runs verification only and MUST NOT publish. |

Release workflows write version-check results, artifact names, checksums and publish/skip status to the GitHub Actions log; they do not log tokens or secret values.

## 4. Tasks

- [x] **Task 1.1**: Audit `.github/workflows/release-binaries.yml` against AC-1 to AC-3; close gaps in tag/version checks, manual-run no-publish behavior, wheel smoke install, binary smoke runs or release asset attachment.
- [x] **Task 1.2**: Remove `.github/workflows/marketplace-release.yml` and test that no workflow publishes the VSIX to a marketplace (AC-4).
- [x] **Task 1.3**: Update `tests/test_release_workflow.py` for AC-1 to AC-5: version mismatch, manual-run no publish, release asset list, no marketplace publishing and version parity.
- [x] **Task 1.4**: Update `docs/releasing.md` and README install paths to match the verified workflow and say what is not published.
- [x] **Task 1.5 (owner-gated)**: After the owner pushes a release tag, verify published artifacts and record evidence for AC-1 to AC-4; fix what that check finds in `scripts/build_standalone.py` and `.github/workflows/release-binaries.yml`.

## Approval

- 2026-12-18: approved by Navid (spec 597b24a231e9)
- 2026-12-24: approved by Navid (spec 5f2c427c0632)

## Scope change

- 2026-12-24: Navid dropped PyPI publishing. The goal, AC-3, AC-5, threat model and Tasks 1.4 and 1.5 no longer cover it, so the approval above predates this text and the spec needs a fresh approval before Task 1.5.

- 2026-12-24: Navid dropped extension marketplace publishing. The goal, AC-4, threat model and Tasks 1.2 to 1.5 no longer cover it.

## Evidence

- 2026-12-18 Task 1.1: `python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-18 Task 1.2: `.venv/bin/python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-18 Task 1.3: `.venv/bin/python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-18 Task 1.4: `.venv/bin/python -m pytest tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-24 Task 1.5: the `v0.0.5` tag run (51522819886) passed the version check, wheel smoke test, four binary builds and the VSIX build. All seven downloaded assets match their recorded SHA-256. The Windows `.sha256` file had a CRLF line ending that `shasum -c` rejects; fixed for the next release.
