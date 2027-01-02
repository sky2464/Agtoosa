# Releasing Agtoosa

`/ag-ship` and `/ag ship` return once auto-merge is on, even when a story completes its version: `.github/workflows/release-on-merge.yml` tags the merged commit after CI passes (DEV-420). GitHub builds and publishes in the background. Use `/ag ship --finish vX.Y.Z` to verify publication and finish Homebrew without tagging again, or `/ag-ship --wait` from the start for the full sequence. These are agent commands, not flags for `agtoosa ship`.

A release is cut by pushing a version tag `vX.Y.Z`. One workflow runs, and it treats manual
`workflow_dispatch` runs as build/verify only: they publish nothing. GitHub Releases is the only place
Agtoosa is published. It is not published to PyPI, the VS Code Marketplace or Open VSX, and no secrets
beyond the workflow's built-in token are needed. Pushing a release tag is owner-gated: the owner runs
`/ag-ship`, and has approved it to push the tag of a finished version and to update the public Homebrew tap.

## See what is left after shipping

`agtoosa ship follow-up` reads GitHub once and shows failed checks on the current branch's pull request, a version on
`main` that is not published, and a `Formula/` version older than the latest release, each with its next step. `/ag`
and `/ag-status` run it when they start (DEV-431). It changes nothing, never waits for CI, and says unknown without
`gh`, a sign-in or a network. Add `--json` for the same facts as data.

## Check delivery history before tagging

Fetch the release tags (`git fetch --tags`) in a clone with history and run `agtoosa release --json`.
For each assigned story the roadmap reports the earliest older local tag containing its archived
spec. A planned spec or a changelog mention alone does not establish delivery. A missing local tag
cannot be checked. The version readiness report also warns about early deliveries in that version.
For example, `v0.0.7` already contains DEV-359, originally assigned to `0.0.8`. Reconcile the current
records rather than shipping the work twice or rewriting an existing tag.

## `.github/workflows/release-binaries.yml`

1. **Version check (`verify-version`):** the `vX.Y.Z` tag must equal both `pyproject.toml` and
   `agtoosa.__version__`. A mismatch exits non-zero before any artifact is built or published.
2. **Wheel and sdist (`build-dist`):** built with `uv build`, checked with `twine check`,
   installed into a clean environment and smoke-run (`agtoosa version`).
3. **Binaries (`build-binaries`):** built with PyInstaller for macOS arm64,
   Linux x86_64 and Windows x86_64, then each binary is smoke-run and its `.sha256` verified.
4. **Extension VSIX (`build-vsix`):** built with `python scripts/build_extension.py` from
   `extension/package.json`.
5. **GitHub Release (`publish-release`):** runs only on a `refs/tags/v` push after the build jobs
   pass. It verifies and attaches the wheel, sdist, three binary
   archives, the VSIX, their `.sha256` files, the demo GIF (`agtoosa-explainer.gif`) and `Formula/agtoosa.rb` generated from the actual
   checksums.

## Install paths

Once the relevant release is published, users can run:

- GitHub Release: wheel, sdist, standalone binaries, VSIX, `.sha256` files and
  `Formula/agtoosa.rb` attached to the `vX.Y.Z` release on
  [GitHub Releases](https://github.com/sky2464/Agtoosa/releases). Install the extension with
  `code --install-extension agtoosa-vscode-<version>.vsix`, or install Python from the release
  assets with `python -m pip install <path-to-wheel>`.
- Standalone binaries from the GitHub Release (all four archives include `.sha256` files)
- Local extension builds: `python scripts/build_extension.py`

## Cutting a release

1. Bump the version in `pyproject.toml`, `agtoosa/__init__.py` and `extension/package.json`; the MCP
   server reads `agtoosa.__version__`. `tests/test_release_workflow.py` checks they match. Then run `agtoosa ship X.Y.Z`: it refuses while a story planned for that version is open, dates
   `CHANGELOG.md` and updates the Master-Plan. See [release planning](release-planning.md).
2. Merge to `main`. When every required workflow passes on the merged commit and its version is new, `release-on-merge.yml` tags it `vX.Y.Z` and calls `release-binaries.yml` to publish. A commit without a version change, or whose tag exists, is never tagged. To tag by hand instead: `git tag vX.Y.Z <commit> && git push origin vX.Y.Z`.
   Publish versions in order, so the newest one ends up marked as latest.
3. With `--wait`, watch the workflow. Otherwise return the Actions URL and resume at step 4 with `--finish` once published. If `verify-version` fails, nothing is published.
4. Verify the GitHub Release assets/checksums, `Formula/agtoosa.rb` and the VSIX for `vX.Y.Z`.
5. Copy the attached `agtoosa.rb` over `Formula/agtoosa.rb` in this repository and merge that. This pull
   request also installs the formula on macOS.
6. From the updated `main`, run `python scripts/update_homebrew_tap.py X.Y.Z`. It downloads each archive, compares it
   with its checksum and pushes the formula to the public tap,
   [homebrew-agtoosa](https://github.com/sky2464/homebrew-agtoosa). It pushes nothing on a mismatch or for a version
   older than the tap has. If it fails, report it and do not edit the tap by hand.

## Not covered

- Package registries: Python packages are distributed only as wheel/sdist assets on GitHub Releases.
- Updating the Homebrew tap from a workflow: that needs a token for the separate `homebrew-agtoosa` repository, so
  `/ag-ship` does it in step 6 instead.
- The Windows binary has no package-manager entry.
- Binaries are unsigned, so macOS and Windows may show a warning on first run.
- Extension marketplaces: the VSIX is only a GitHub Release asset, so editors do not update it on their own.

## Before the tag is pushed

`agtoosa next step "release it" --release-facts facts.json` reads the facts you collected (merged commit, required
checks, existing remote tag, staged work, version numbers, open stories, evidence) and answers `ready to tag`,
`already tagged`, `manual follow-up` or `blocked` with reasons. It pushes nothing. After an automated tag push the
release is pending until `gh release view` shows a published release with every asset; it is not called shipped before.
