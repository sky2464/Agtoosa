# Repository Guidelines

## Project Overview & Layout

- Agtoosa is a Python 3.11+ graph-native engineering engine. It indexes a workspace into a local SQLite/FTS5 graph (`.agtoosa/graph.db`) and exposes it through the CLI, MCP server, CI gates, and Studio web UI.
- `agtoosa/core/` holds domain models and security helpers; `parser/` indexes source and resolves symbols; `graph/` provides storage, queries, metrics, and visualization (`graph/web/` is vanilla HTML/CSS/JS Studio assets bundled inline by the visualizer); `cli/` and `mcp/` are entrypoints. `workflow/` holds the plan/spec/build/ship lifecycle (`next_router`, `build_loop`, `plan_*`, `spec_*`, `hook_guard`). Other subsystems: `review/`, `refactor/`, `federation/`, `observability/`, `security/`, `semantic/`, `c4/`, `benchmark/`, `watcher/`, `repair/`.
- `extension/` is the VS Code/Cursor extension (`extension.js`, `package.json`); `docs/specs/` holds per-story specs; `docs/Master-Plan.md` and `docs/architecture/` hold plans and C4 diagrams; `scripts/` and `Formula/` support packaging/distribution.
- Entrypoints: the `agtoosa` console script maps to `agtoosa.cli.main:main`. `python -m agtoosa` and `bin/agtoosa` work from the repo root without installing.

## Commands

- Setup: `python3 -m venv .venv && source .venv/bin/activate && python -m pip install -e '.[dev]'`
- All tests: `python -m pytest -n auto --dist loadfile` (run from repo root; `loadfile` keeps each file in one worker). Focused: `python -m pytest tests/test_parser.py -q`.
- A pull request runs only the tests the graph links to its changes (`scripts/ci_scope.py`, `agtoosa/workflow/related_tests.py`). After a merge that changed code, `main` runs the full suite on Linux (two Python versions, and once with the tree-sitter grammars) and on Windows in four shards. Leave the full suite to CI when shipping; run `agtoosa test scope --base-ref origin/main --run` locally. No job installs the package (only test tools, plus grammars in the second), so tests must pass from repo-root import paths without relying on installed package metadata.
- Full local suite without skips: run `agtoosa graph build` first. Slice tests in `tests/test_feature_lens.py` skip when `.agtoosa/graph.db` is absent.
- Index workspace: `agtoosa graph build [--clean]`. Launch Studio: `agtoosa graph view --serve --open` (port 8080, auto-port fallback).
- Architecture gate: `agtoosa graph build` then `agtoosa review --strict`, which checks uncommitted files only; run `agtoosa ci review --base-ref origin/main` to check the whole branch. CI workflows use `agtoosa ci review --base-ref ...` and `agtoosa ci benchmark --base ... --threshold 10.0 --strict`.
- Package extension: `python scripts/build_extension.py` (stdlib only; writes `dist/*.vsix`). Build Python dists: `uv build`.

## Architecture Rules & Gotchas

- Tier hierarchy is enforced in `agtoosa/review/intelligence.py`: Tier 1 = `cli`/`mcp`; Tier 2 = `parser`, `graph`, `review`, `watcher`, `refactor`, `federation`, `observability`, `c4`, `benchmark`, `semantic`, `security`, `repair`, `workflow` (plus `core/context_compiler`, `core/lifecycle`, `core/topology_compiler`); Tier 3 = `core` (`core/model` and `core/security` especially). Higher tier numbers must never import lower tier numbers; violations are `LAYER_VIOLATION` errors.
- `pyproject.toml` must keep `project.dependencies = []` (asserted by `tests/test_distribution.py`). Optional `networkx` lives behind the `full` extra and must stay optional.
- Preserve workspace-boundary path checks and secret redaction in `agtoosa/core/security.py` (used by the scanner).
- Version strings must stay aligned across `pyproject.toml`, `agtoosa/__init__.py`, the MCP server version, and `extension/package.json`; tests assert this.
- `tests/test_spec_cli.py` requires every `.md` in `docs/specs/` and `docs/archive/specs/` to parse to exactly one story with a unique ID, so do not put other Markdown files there. `tests/test_playbooks.py` verifies concrete `file:agtoosa/...` paths referenced in `graph/web/js/playbooks.js` exist on disk.
- For a new story, use the next `DEV-` number above the highest one in `docs/specs/`, `docs/archive/specs/` and `docs/Master-Plan.md`; never reuse an ID. `agtoosa spec new` picks it and also skips numbers held by branches. Update architecture/spec docs and `docs/Master-Plan.md` when behavior changes.
- Lint (CI, correctness rules only): `ruff check agtoosa --select E9,F63,F7,F82`. No formatter or typecheck command is configured; do not invent one.

## Testing, Style & Process

- pytest-style tests and `unittest.TestCase` suites coexist; use temporary workspaces/databases and add regression tests including failure paths.
- Follow existing style: 4-space Python, `snake_case` modules/functions, `PascalCase` classes, `UPPER_CASE` constants; JS camelCase. Preserve existing type hints and docstrings.
- Commit subjects use Conventional Commits (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, optional scope like `feat(DEV-004):`). One PR per Epic/Spec; keep CI green. `/ag-ship` also tags and publishes a version once its last story is merged and CI on that commit is green (`docs/releasing.md`). Run `agtoosa merge-driver install` once per clone so parallel stories merge without plan or changelog conflicts (`docs/merge-driver.md`).
- Never commit secrets or `.env`, local `.agtoosa/` state, databases, `.venv/`, `build/`, `dist/`, or generated packaging artifacts.

<!-- AGTOOSA_AGENT_RULES_START -->
## Architectural Guardrails & Graph-Native Workflow (AgToosa)

This repository is governed by AgToosa architectural knowledge graph and quality gates.
All AI agents working in this workspace must adhere to the following workflow:

1. **Pre-Flight Architecture Discovery**:
   Before modifying existing modules, classes, or dependencies, query the codebase topology and blast radius:
   ```bash
   agtoosa query "<feature_or_symbol>" --budget 1500
   ```

2. **Continuous Graph Synchronization**:
   Whenever you add, modify, or delete files, refresh the local knowledge graph:
   ```bash
   agtoosa graph build
   ```

3. **Architecture Quality Gate & Boundary Verification**:
   Before completing tasks or committing changes, verify architectural invariants (zero cycles, strict layer boundaries):
   ```bash
   agtoosa review
   ```
   Do not commit code if `agtoosa review` reports circular dependencies or unauthorized layer crossing.

4. **Emergency Rollback**:
   If an automated refactoring or migration causes architectural regressions, invoke:
   ```bash
   agtoosa refactor rollback
   ```
<!-- AGTOOSA_AGENT_RULES_END -->
