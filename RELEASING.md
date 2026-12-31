# Releasing

The full procedure lives in [docs/releasing.md](docs/releasing.md). In short:

1. Keep the version aligned in `pyproject.toml`, `agtoosa/__init__.py`, the MCP server and `extension/package.json` (tests enforce this), then run `python scripts/build_manifests.py` so the plugin manifests match.
2. Make sure CI is green: tests with and without grammars and on Windows, the architecture gate, the container image job, and `tests/test_benchmark_claims.py` (benchmark numbers must match their reports).
3. Run `agtoosa ship X.Y.Z`, which dates `CHANGELOG.md` and the Master-Plan once every story of that version is done, then push the tag `vX.Y.Z`. Pushing a release tag is owner-gated.
4. `.github/workflows/release-binaries.yml` builds the wheel, sdist, binaries and VSIX, checks them and attaches them to the GitHub Release with the demo GIF. Nothing is published to PyPI or extension marketplaces.
