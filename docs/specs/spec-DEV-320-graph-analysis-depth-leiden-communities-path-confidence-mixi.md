# DEV-320: Graph analysis depth: Leiden communities, path confidence, mixin edges, wider grammars

> **Cycle:** DEV-320  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Track is product; IDs DEV-320..DEV-324 are the next free numbers (DEV-319 already exists).
- Zero-dependency core (`project.dependencies = []`) and the tier rules in `agtoosa/review/intelligence.py` bind every task: new heavy code sits behind an optional extra and Tier 2 never imports Tier 1.
- Provenance already exists as `EXTRACTED`/`INFERRED` in `agtoosa/core/model.py` and `agtoosa/semantic/guard.py`; specs reuse it rather than adding a new scheme.
- `agtoosa/graph/community.py` (DEV-048) runs greedy modularity optimisation on Newman's Q = sum_c [ e_c/m - (a_c/2m)^2 ]; it can return communities that are internally disconnected, which Leiden refinement fixes.
- `find_path` in `agtoosa/graph/query.py` is an unweighted BFS and reports no confidence.
- Inheritance edges exist (Swift parser, `agtoosa/parser/capabilities.py`); mixins are not a distinct edge kind.
- About 18 extensions are mapped through `agtoosa/parser/polyglot_parser.py` and `agtoosa/parser/grammar_adapters.py`.

### Asked and answered

- **Q1**: How should the five gap categories map to specs? — **Answer:** 5 specs, drop hosted connectors (Sentry/Jira-style ticket ingest is out of scope as non-local).
- **Q2**: Which math should be pinned for communities and path confidence? — **Answer:** Leiden refinement on the existing modularity Q; path confidence = minimum edge confidence (weakest hop), stdlib only.

### Assumptions

- Edge confidence weights: EXTRACTED = 1.0, INFERRED = 0.6, AMBIGUOUS = 0.3, held in one constant table in `agtoosa/core/model.py`.
- Leiden runs to a fixed point with a seeded deterministic node order; resolution gamma defaults to 1.0.
- New grammars are optional (`agtoosa[grammars]`); without them the regex fallback reports `unavailable` truthfully.
- Out of scope: hosted ticket/incident connectors and any cloud service.

## 1. Goal Contract

- Outcome: Make communities well-connected via Leiden refinement, score every path by its weakest hop, record mixin edges, and cover more languages through optional grammars.
- Success proof: `python -m pytest tests/test_communities.py tests/test_path_confidence.py tests/test_grammar_adapters.py -q` passes and `agtoosa path A B --json` prints `confidence` and `weakest_hop`.

## 2. Acceptance Criteria

- **AC-1**: Leiden refinement: a test shows that every community returned by `detect_communities_modularity` induces a connected subgraph, and Q(after) >= Q(before) on the existing ground-truth fixtures.
- **AC-2**: Determinism: identical graph input yields byte-identical partitions across 3 runs.
- **AC-3**: Path confidence: `find_path` returns `confidence = min(w(e) for e in path)` and the `weakest_hop` edge; ties among shortest paths are broken by the highest minimum confidence (bottleneck shortest path).
- **AC-4**: Mixins: Python multiple-base classes whose base name ends in `Mixin`, Ruby `include`/`extend` and TS/JS `Object.assign(X.prototype, ...)` produce `mixes_in` edges tagged EXTRACTED.
- **AC-5**: Grammars: at least 10 more languages (Go, Rust, Java, Kotlin, C, C++, C#, Ruby, PHP, Scala) parse functions, classes and imports when their grammar is installed, and report `unavailable` otherwise.
- **AC-6**: `agtoosa review --strict` reports no new cycles or layer violations.

## 3. Tasks

- [x] **Task 1.1**: Do: add a Leiden refinement phase (local moving, then refining within each community, then aggregation) after the greedy pass. Change only: `agtoosa/graph/community.py`, `tests/test_communities.py`. Leave alone: `agtoosa/graph/metrics.py` callers' signatures. Test: connectivity and Q-monotonic fixtures. Done when: `python -m pytest tests/test_communities.py -q` passes. (AC-1, AC-2)
- [x] **Task 1.2**: Do: add the edge-confidence weight table and bottleneck-path scoring to `find_path`; expose it in `agtoosa path --json`. Change only: `agtoosa/core/model.py`, `agtoosa/graph/query.py`, `agtoosa/cli/graph_cmd.py`, `tests/test_path_confidence.py`. Leave alone: BFS depth limit. Test: weakest-hop and tie-break cases. Done when: `python -m pytest tests/test_path_confidence.py -q` passes. (AC-3)
- [x] **Task 1.3**: Do: emit `mixes_in` edges for the three languages. Change only: `agtoosa/parser/python_parser.py`, `agtoosa/parser/js_ts_parser.py`, `agtoosa/parser/polyglot_parser.py`, `tests/test_mixin_edges.py`. Leave alone: existing `inherits` edges. Test: one fixture per language. Done when: `python -m pytest tests/test_mixin_edges.py -q` passes. (AC-4)
- [x] **Task 1.4**: Do: register the 10 grammars as optional adapters with truthful availability. Change only: `agtoosa/parser/grammar_adapters.py`, `pyproject.toml`, `tests/test_grammar_adapters.py`. Leave alone: `project.dependencies`. Test: available and unavailable paths. Done when: `python -m pytest tests/test_grammar_adapters.py tests/test_distribution.py -q` passes. (AC-5, AC-6)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/graph/community.py`: `detect_communities_modularity`
  - Called by: `_detect_communities` in `agtoosa/graph/metrics.py`, `analyze_communities` in `agtoosa/graph/wiki.py`
  - Tests: `test_sparse_graph_reports_unavailable` in `tests/test_communities.py`, `test_ground_truth_modularity_partitions` in `tests/test_communities.py`, `test_deterministic_partitions` in `tests/test_communities.py` and 1 more
- `agtoosa/core/context_selection.py`: `score_nodes`
  - Called by: nothing outside this file
  - Tests: `test_tests_and_docs_rank_below_the_code_they_describe` in `tests/test_context_budget.py`
- `video/src/Explainer.tsx`: `hop`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/graph/metrics.py`: `_detect_communities`
  - Called by: nothing outside this file
  - Tests: `test_exporter_metrics_and_visualizer` in `tests/test_verified_graph_a.py`
- `agtoosa/graph/wiki.py`: `analyze_communities`
  - Called by: `cmd_wiki_metrics` in `agtoosa/cli/graph_cmd.py`
  - Tests: `test_martin_metrics_calculation` in `tests/test_living_wiki.py`, `test_c4_diagram_embedding` in `tests/test_living_wiki.py`

## Approval

- 2026-12-25: approved by Navid (spec 9a5d8a8dadc3), recorded by an agent
