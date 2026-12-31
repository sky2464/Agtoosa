# Releasing

The full procedure lives in [docs/releasing.md](docs/releasing.md). In short:

1. Align `pyproject.toml`, `agtoosa/__init__.py`, the MCP initialize response and `extension/package.json`. Run `python scripts/build_manifests.py` and include `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json` and `gemini-extension.json` in the release commit. A mismatch blocks the builds.
2. Check `agtoosa release --json` for early deliveries, then run `agtoosa ship X.Y.Z` to date `CHANGELOG.md` and the Master-Plan. Merge the complete release commit into `main`.
3. Wait for successful `main` push runs on that exact commit for `pytest.yml` (including grammars and Windows), `agtoosa-ci-gate.yml`, `agtoosa-verify.yml` and `ci.yml`. Check `tests/test_benchmark_claims.py` too. Only then push the owner-approved tag `vX.Y.Z` at that commit. A green PR or another SHA is not sufficient. If the checks are still running, wait and rerun the failed tag job; never move a published tag.
4. `.github/workflows/release-binaries.yml` builds the wheel, sdist, binaries and VSIX, checks them and attaches them to the GitHub Release with the demo GIF. Nothing is published to PyPI or extension marketplaces.
5. The publish job verifies the generated formula's version, archive URLs and SHA-256 values against the staged binaries before upload. Use that verified release asset for the subsequent Homebrew update, not a prediction of future checksums. Manual workflow runs build only.
