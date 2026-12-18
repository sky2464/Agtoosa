# Releasing Agtoosa

Pushing a tag `vX.Y.Z` runs `.github/workflows/release-binaries.yml`:

1. **Version check:** the tag must equal `pyproject.toml` and `agtoosa.__version__`, or the run stops.
2. **Wheel and sdist** are built, checked with `twine check`, installed into a clean environment and run (`agtoosa version`).
3. **Binaries** for macOS arm64, macOS Intel, Linux x86_64 and Windows x86_64 are built with PyInstaller and each is run once.
4. **PyPI:** published with trusted publishing (OpenID Connect). No token or password is stored in the repo or in GitHub secrets. Only a tag run publishes; a manual run is a dry run.
5. **GitHub Release:** archives, `.sha256` files and `Formula/agtoosa.rb` (with real checksums) are attached.

Users then run `uvx agtoosa init`, `uv tool install agtoosa`, `pipx install agtoosa`, or download a binary.

## One-time setup (owner)

1. On pypi.org: **Your projects → Publishing → Add a new pending publisher** with
   - PyPI project name: `agtoosa`
   - Owner: `sky2464`
   - Repository name: `Agtoosa`
   - Workflow name: `release-binaries.yml`
   - Environment name: `pypi`
2. On GitHub: **Settings → Environments → New environment** named `pypi`. Optionally add yourself as a required reviewer so each publish waits for a click.

## Cutting a release

1. Bump the version in `pyproject.toml` and `agtoosa/__init__.py` (a test keeps them equal).
2. Merge to main with green CI, then `git tag vX.Y.Z && git push origin vX.Y.Z`.
3. Watch the run. If `verify-version` fails nothing is published.

## Not covered

- A Homebrew tap: the formula is attached to each release, but `brew install agtoosa` needs a separate `homebrew-agtoosa` repository that this workflow does not update.
- The Windows binary has no package-manager entry.
- Binaries are unsigned, so macOS and Windows may show a warning on first run.
- The VS Code / Open VSX extension has its own workflow (`marketplace-release.yml`) and its own credentials.
