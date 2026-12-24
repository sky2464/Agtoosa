# Releasing Agtoosa

A release is cut by pushing a version tag `vX.Y.Z`. Two workflows run, and both treat manual
`workflow_dispatch` runs as build/verify only: they publish nothing. GitHub Release hosting is the
default and the extension marketplaces are optional. Agtoosa is not published to PyPI.

## `.github/workflows/release-binaries.yml`

1. **Version check (`verify-version`):** the `vX.Y.Z` tag must equal both `pyproject.toml` and
   `agtoosa.__version__`. A mismatch exits non-zero before any artifact is built or published.
2. **Wheel and sdist (`build-dist`):** built with `uv build`, checked with `twine check`,
   installed into a clean environment and smoke-run (`agtoosa version`).
3. **Binaries (`build-binaries`):** built with PyInstaller for macOS arm64, macOS x86_64,
   Linux x86_64 and Windows x86_64, then each binary is smoke-run and its `.sha256` verified.
4. **Extension VSIX (`build-vsix`):** built with `python scripts/build_extension.py` from
   `extension/package.json`.
5. **GitHub Release (`publish-release`):** runs only on a `refs/tags/v` push after the build jobs
   pass. It verifies and attaches the wheel, sdist, four binary
   archives, the VSIX, their `.sha256` files and `Formula/agtoosa.rb` generated from the actual
   checksums.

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

- GitHub Release (default): wheel, sdist, standalone binaries, VSIX, `.sha256` files and
  `Formula/agtoosa.rb` attached to the `vX.Y.Z` release on
  [GitHub Releases](https://github.com/sky2464/Agtoosa/releases). Install the extension with
  `code --install-extension agtoosa-vscode-<version>.vsix`, or install Python from the release
  assets with `python -m pip install <path-to-wheel>`.
- Standalone binaries from the GitHub Release (all four archives include `.sha256` files)
- VS Code Marketplace and Open VSX extension `agtoosa.agtoosa-vscode` (built from
  `extension/package.json`; local builds: `python scripts/build_extension.py`)

## One-time setup (owner-gated)

These external accounts and credentials are owner-gated: never create them or push tags from an agent.
GitHub Release assets need no extra secrets beyond the workflow's built-in token.

1. **VS Code Marketplace (optional):** create/confirm the `agtoosa` publisher in the marketplace,
   create a Marketplace publishing token (PAT), and add it as the repository secret `VSCE_PAT`
   (**Settings → Secrets and variables → Actions**).
2. **Open VSX (optional):** create/confirm the `agtoosa` publisher at open-vsx.org, create an access
   token, and add it as the repository secret `OVSX_PAT`.
3. Confirm `extension/package.json` uses publisher `agtoosa`, name `agtoosa-vscode`, and the same
   version as `pyproject.toml` and `agtoosa/__init__.py` (tested by `tests/test_release_workflow.py`).

## Cutting a release

1. Bump the version in `pyproject.toml`, `agtoosa/__init__.py` and `extension/package.json`; the MCP
   server reads `agtoosa.__version__`. Update `CHANGELOG.md`.
2. Merge to `main` with green CI, then `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. Watch both workflows. If `verify-version` fails, nothing is published. Missing marketplace secrets
   are reported as skipped in the run summary, and the VSIX artifact is still built and attached to
   the GitHub Release.
4. Verify the GitHub Release assets/checksums, `Formula/agtoosa.rb`, the VSIX, and (when configured) the
   VS Code Marketplace and Open VSX listings for `vX.Y.Z`.
5. Copy the attached `agtoosa.rb` over `Formula/agtoosa.rb` in this repository. Updating the public
   tap with it needs the owner's approval (issue 27).

## Not covered

- Package registries: Python packages are distributed only as wheel/sdist assets on GitHub Releases.
- A Homebrew tap: the formula is attached to each release, but `brew install agtoosa` needs a separate
  `homebrew-agtoosa` repository that these workflows do not update.
- The Windows binary has no package-manager entry.
- Binaries are unsigned, so macOS and Windows may show a warning on first run.
- Marketplace publisher accounts, tokens and the first publication remain owner-gated; missing tokens
  skip publishing rather than failing the GitHub release.
