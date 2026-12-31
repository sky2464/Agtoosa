# CLAUDE.md

Agtoosa: a graph-native engineering OS (Python 3.11+, zero runtime dependencies). It indexes a workspace into a SQLite graph and enforces architecture rules via CLI, MCP server, CI gate and a Studio web UI. See `AGENTS.md` for the full contributor guidelines; this file is the short version plus gate rules.

## Commands (run from repo root)
- Setup: `python3 -m venv .venv && source .venv/bin/activate && python -m pip install -e '.[dev]'`
- All tests: `python -m pytest -n auto --dist loadfile`; focused: `python -m pytest tests/test_parser.py -q`
- Re-run only failing tests while fixing; run the whole suite once before pushing.
- Index: `agtoosa graph build`; Studio: `agtoosa graph view --serve --open` (port 8080)
- Architecture gate (must be green before merge): `agtoosa graph build` then `agtoosa review --strict` (uncommitted files only); whole branch, as CI: `agtoosa ci review --base-ref origin/main`
- After adding modules: `agtoosa arch-map init --update`
- Once per clone: `agtoosa merge-driver install`, so `CHANGELOG.md`, the Master-Plan and `plan.json` merge by story
- Build dists: `uv build`

## Layout
- `agtoosa/core/` domain models and lifecycle (Tier 3, dependency-free). `agtoosa/workflow/` holds build_loop, hook_guard, intake, next_router (moved out of core in PR #129).
- `parser/` indexing, `graph/` storage/query/Studio (`graph/web/` is HTML/CSS/JS), `cli/` and `mcp/` entrypoints, plus `review/`, `refactor/`, `federation/`, `observability/`, `security/`, `semantic/`, `c4/`, `benchmark/`.
- `extension/` VS Code/Cursor extension; `docs/` master plan (`docs/Master-Plan.md`), architecture, ADRs, specs; `scripts/`, `Formula/` distribution.

## Gate rules and gotchas
- Core (Tier 3) code must not call `GraphStore` methods directly from helper modules; pass data in.
- The graph resolver is name-based: helper names equal to graph symbols (`log`, `split`, `link`, `lookup`, `search`, `add`) cause false LAYER_VIOLATIONs. Pick distinct names.
- If the gate looks wrong, run `rm -f .agtoosa/graph.db*` and rebuild before debugging.
- CLI command names `ingest` and `evidence` are already taken in `cli/main.py`.
- Keep the core dependency-free; optional integrations stay optional (e.g. `networkx` via `.[full]`).
- Preserve workspace-boundary checks and secret redaction. Never commit `.env`, `.agtoosa/`, databases, `.venv`, `build/` or `dist/`.

## Style and process
- 4-space indent, `snake_case` functions/modules, `PascalCase` classes, `UPPER_CASE` constants; JS camelCase. Match existing type hints and docstrings.
- Tests: `tests/test_*.py`, use temp workspaces/DBs, add regression tests incl. failure paths.
- Commits: `feat:`, `fix:`, `docs:`, `test:`, `refactor:` (optional scope, e.g. `feat(DEV-004):`).
- One PR per Epic or Spec, not many small PRs. Merge on green CI. Update architecture/spec docs when behavior changes.
- Never add `Co-authored-by` or other AI attribution to commits or PRs, and never author commits as Claude. The only contributor is Navid.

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
