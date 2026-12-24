# Repository Guidelines

## Project Overview & Layout

- Agtoosa is a Python 3.11+ graph-native engineering engine. It indexes a workspace into a local SQLite/FTS5 graph (`.agtoosa/graph.db`) and exposes it through the CLI, MCP server, CI gates, and Studio web UI.
- `agtoosa/core/` holds domain models and security helpers; `parser/` indexes source and resolves symbols; `graph/` provides storage, queries, metrics, and visualization (`graph/web/` is vanilla HTML/CSS/JS Studio assets bundled inline by the visualizer); `cli/` and `mcp/` are entrypoints. Other subsystems: `review/`, `refactor/`, `federation/`, `observability/`, `security/`, `semantic/`, `c4/`, `benchmark/`, `watcher/`, `repair/`.
- `extension/` is the VS Code/Cursor extension (`extension.js`, `package.json`); `docs/specs/` holds per-story specs; `docs/Master-Plan.md` and `docs/architecture/` hold plans and C4 diagrams; `scripts/` and `Formula/` support packaging/distribution.
- Entrypoints: the `agtoosa` console script maps to `agtoosa.cli.main:main`. `python -m agtoosa` and `bin/agtoosa` work from the repo root without installing.

## Commands

- Setup: `python3 -m venv .venv && source .venv/bin/activate && python -m pip install -e '.[dev]'`
- All tests: `python -m pytest -n auto --dist loadfile` (run from repo root; `loadfile` keeps each file in one worker). Focused: `python -m pytest tests/test_parser.py -q`.
- CI's pytest job installs only `pytest`, `pytest-xdist` and `networkx` and does not install the package, so tests must pass from repo-root import paths without relying on installed package metadata.
- Full local suite without skips: run `agtoosa graph build` first. `tests/test_feature_lens.py`, `test_playbooks.py`, `test_semantic_zoom.py`, and `test_swimlane_layout.py` skip when `.agtoosa/graph.db` is absent.
- Index workspace: `agtoosa graph build [--clean]`. Launch Studio: `agtoosa graph view --serve --open` (port 8080, auto-port fallback).
- Architecture gate: `agtoosa graph build` then `agtoosa review --strict`, which checks uncommitted files only; run `agtoosa ci review --base-ref origin/main` to check the whole branch. CI workflows use `agtoosa ci review --base-ref ...` and `agtoosa ci benchmark --base ... --threshold 10.0 --strict`.
- Package extension: `python scripts/build_extension.py` (stdlib only; writes `dist/*.vsix`). Build Python dists: `uv build`.

## Architecture Rules & Gotchas

- Tier hierarchy is enforced in `agtoosa/review/intelligence.py`: Tier 1 = `cli`/`mcp`; Tier 2 = `parser`, `graph`, `review`, `watcher`, `refactor`, `federation`, `observability`, `c4`, `benchmark`, `semantic`, `security`, `repair` (plus `core/context_compiler`, `core/lifecycle`, `core/topology_compiler`); Tier 3 = `core` (`core/model` and `core/security` especially). Higher tier numbers must never import lower tier numbers; violations are `LAYER_VIOLATION` errors.
- `pyproject.toml` must keep `project.dependencies = []` (asserted by `tests/test_distribution.py`). Optional `networkx` lives behind the `full` extra and must stay optional.
- Preserve workspace-boundary path checks and secret redaction in `agtoosa/core/security.py` (used by the scanner).
- Version strings must stay aligned across `pyproject.toml`, `agtoosa/__init__.py`, the MCP server version, and `extension/package.json`; tests assert this.
- `tests/test_spec_cli.py` asserts exactly 49 `docs/specs/*.md` files; adding or removing a spec requires updating that test. `tests/test_playbooks.py` verifies concrete `file:agtoosa/...` paths referenced in `graph/web/js/playbooks.js` exist on disk.
- New story IDs start at `DEV-225` (legacy Bash series owns DEV-001..224; existing DEV-001..071 are the Agtoosa2 series). Update architecture/spec docs and `docs/Master-Plan.md` when behavior changes.
- No lint, formatter, or typecheck command is configured (only `[tool.pyrefly]` settings in `pyproject.toml`); do not invent one.

## Testing, Style & Process

- pytest-style tests and `unittest.TestCase` suites coexist; use temporary workspaces/databases and add regression tests including failure paths.
- Follow existing style: 4-space Python, `snake_case` modules/functions, `PascalCase` classes, `UPPER_CASE` constants; JS camelCase. Preserve existing type hints and docstrings.
- Commit subjects use Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, optional scope like `feat(DEV-004):`). One PR per Epic/Spec; keep CI green.
- Never commit secrets or `.env`, local `.agtoosa/` state, databases, `.venv/`, `build/`, `dist/`, or generated packaging artifacts.
