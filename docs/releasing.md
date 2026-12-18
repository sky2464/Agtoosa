# Releasing Agtoosa

A release is cut by pushing a version tag `vX.Y.Z`. Two workflows run, and both treat manual
`workflow_dispatch` runs as build/verify only: they publish nothing.

## `.github/workflows/release-binaries.yml`

1. **Version check (`verify-version`):** the `vX.Y.Z` tag must equal both `pyproject.toml` and
   `agtoosa.__version__`. A mismatch exits non-zero before any artifact is built or published.
2. **Wheel and sdist (`build-pypi`):** built with `uv build`, checked with `twine check`,
   installed into a clean environment and smoke-run (`agtoosa version`).
3. **Binaries (`build-binaries`):** built with PyInstaller for macOS arm64, macOS x86_64,
   Linux x86_64 and Windows x86_64, then each binary is smoke-run and its `.sha256` verified.
4. **PyPI (`publish-pypi`):** runs only on a `refs/tags/v` push; `workflow_dispatch` never
   reaches it. It uses PyPI trusted publishing (OpenID Connect) in the GitHub `pypi` environment;
   no long-lived PyPI token or password is stored in the repo or GitHub secrets.
5. **GitHub Release (`publish-release`):** runs only on a `refs/tags/v` push after PyPI. It verifies
   and attaches the wheel, sdist, four binary archives, their `.sha256` files and
   `Formula/agtoosa.rb` generated from the actual checksums.

## `.github/workflows/marketplace-release.yml`

1. Builds the VSIX with `python scripts/build_extension.py` and uploads it as the
   `agtoosa-vscode-vsix` artifact.
2. On a `refs/tags/v` push, reads the `VSCE_PAT` and `OVSX_PAT` GitHub secrets:
   - configured token: publishes that VSIX to the matching marketplace;
   - missing token: reports `skipped: VSCE_PAT secret is not configured` or
     `skipped: OVSX_PAT secret is not configured` and does not claim success;
   - manual `workflow_dispatch`: reports `skipped: manual run publishes nothing` for both.
3. A failed configured publish fails the step; it never silently succeeds. Outcomes are written to
   the job log and `GITHUB_STEP_SUMMARY` without printing token values.

## Install paths

Once the relevant release is published, users can run:

- PyPI: `uvx agtoosa init`, `uv tool install agtoosa`, `pipx install agtoosa`, or
  `python -m pip install agtoosa`
- Standalone binaries from the GitHub Release (all four archives include `.sha256` files)
- VS Code Marketplace and Open VSX extension `agtoosa.agtoosa-vscode` (built from
  `extension/package.json`; local builds: `python scripts/build_extension.py`)

## One-time setup (owner-gated)

These external accounts and credentials are owner-gated: never create them or push tags from an agent.

1. **PyPI trusted publishing:** on pypi.org go to **Your projects → Publishing → Add a new pending
   publisher** with:
   - PyPI project name: `agtoosa`
   - Owner: `sky2464`
   - Repository name: `Agtoosa`
   - Workflow name: `release-binaries.yml`
   - Environment name: `pypi`
2. **GitHub `pypi` environment:** **Settings → Environments → New environment** named `pypi`.
   Optionally require a reviewer so each publish waits for approval.
3. **VS Code Marketplace:** create/confirm the `agtoosa` publisher in the marketplace, create a
   Marketplace publishing token (PAT), and add it as the repository secret `VSCE_PAT`
   (**Settings → Secrets and variables → Actions**).
4. **Open VSX:** create/confirm the `agtoosa` publisher at open-vsx.org, create an access token, and
   add it as the repository secret `OVSX_PAT`.
5. Confirm `extension/package.json` uses publisher `agtoosa`, name `agtoosa-vscode`, and the same
   version as `pyproject.toml` and `agtoosa/__init__.py` (tested by `tests/test_release_workflow.py`).

## Cutting a release

1. Bump the version in `pyproject.toml`, `agtoosa/__init__.py` and `extension/package.json`; the MCP
   server reads `agtoosa.__version__`. Update `CHANGELOG.md`.
2. Merge to `main` with green CI, then `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. Watch both workflows. If `verify-version` fails, nothing is published. Missing marketplace secrets
   are reported as skipped in the run summary, and the VSIX artifact is still built.
4. After the owner-gated publish, verify the PyPI files, GitHub Release assets/checksums,
   `Formula/agtoosa.rb`, and the VS Code Marketplace and Open VSX listings for `vX.Y.Z`.

## Not covered

- A Homebrew tap: the formula is attached to each release, but `brew install agtoosa` needs a separate
  `homebrew-agtoosa` repository that these workflows do not update.
- The Windows binary has no package-manager entry.
- Binaries are unsigned, so macOS and Windows may show a warning on first run.
- Marketplace publisher accounts, tokens and the first publication remain owner-gated; missing tokens
  skip publishing rather than failing the binary/PyPI release.
