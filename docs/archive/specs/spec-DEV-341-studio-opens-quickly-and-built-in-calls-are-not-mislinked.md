# DEV-341: Studio opens quickly, scans show only the graph, and built-in calls are not mislinked

> **Cycle:** DEV-341  
> **Status:** ✅ Shipped  
> **Type:** quick

---

## Why this spec

- These fixes were already built in the working folder with tests, but no spec owned `scan_cmd.py`, `page_cache.py` or `slice_engine.py`, so the CI gate blocked them.
- Navid asked for DEV-320 to DEV-324 to be shipped with the merge blockers fixed (2026-12-30). An agent wrote this spec for that; Navid was not interviewed.

## 1. Goal Contract

- Outcome: A large project's Studio answers at once and reloads without rebuilding, a scan's Studio offers only the graph it has, and a call to a built-in method is never recorded as a proven call to project code.
- Success proof: python -m pytest tests/test_studio_page_cache.py tests/test_studio_scripts.py tests/test_symbol_resolution.py -q passes.

## 2. Acceptance Criteria

- **AC-1**: Studio builds its page once in the background and serves the same page until the graph, an indexed file or a Studio asset changes.
- **AC-2**: While the page is being built, the browser gets a 202 'Preparing Studio' page that reloads itself, and a failed build is reported and tried again.
- **AC-3**: agtoosa scan --serve opens on the graph and hides Home, Specs, Plan and Agents; a normal Studio still shows them.
- **AC-4**: A call on an untyped receiver whose name is a built-in method is recorded as ambiguous, and production code never links to a definition that exists only in a test file.

## 3. Tasks

- [x] **Task 1.1**: Do: build and keep the page in the background, and read each feature slice from one graph index. Change only: `agtoosa/graph/page_cache.py`, `agtoosa/graph/server.py`, `agtoosa/graph/slice_engine.py`, `agtoosa/graph/visualizer.py`, `agtoosa/cli/scan_cmd.py`, `tests/test_studio_page_cache.py`. Test: reload, slow build and failed build. Done when: `python -m pytest tests/test_studio_page_cache.py -q` passes. (AC-1, AC-2)
- [x] **Task 1.2**: Do: hide the screens a scan has no data for. Change only: `agtoosa/graph/web/index.html`, `agtoosa/graph/web/css/layout.css`, `agtoosa/graph/web/js/home_view.js`, `agtoosa/graph/web/js/runs_view.js`, `tests/test_studio_scripts.py`. Test: scan and normal sessions. Done when: `python -m pytest tests/test_studio_scripts.py -q` passes. (AC-3)
- [x] **Task 1.3**: Do: treat a unique name as a candidate, not proof, for built-in method names and test-only definitions. Change only: `agtoosa/parser/resolver.py`, `tests/test_symbol_resolution.py`. Test: built-in names, imported modules and test-only targets. Done when: `python -m pytest tests/test_symbol_resolution.py -q` passes. (AC-4)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/graph/page_cache.py`: `current_page`, `StudioPageCache`, `source_mark`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`, `_serve` in `agtoosa/cli/scan_cmd.py`, `do_GET` in `agtoosa/graph/server.py` and 1 more
  - Tests: `make_cache` in `tests/test_studio_page_cache.py`, `test_a_reload_reuses_the_page_until_a_source_changes` in `tests/test_studio_page_cache.py`, `test_a_slow_build_answers_at_once_and_is_built_only_once` in `tests/test_studio_page_cache.py` and 2 more
- `agtoosa/graph/server.py`: `run_studio_server`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`, `_serve` in `agtoosa/cli/scan_cmd.py`
  - Tests: `test_server_agent_enforce_endpoint` in `tests/test_genesis_onboarding.py`, `test_studio_over_a_scan_is_read_only` in `tests/test_scan.py`, `serve` in `tests/test_studio_api.py` and 9 more
- `agtoosa/graph/web/js/home_view.js`: `showStudioScreen`, `refreshStudio`, `studioAct`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/parser/resolver.py`: `_receiver_module_keys`, `ResolutionCandidate`, `resolve_node_candidates`
  - Called by: `verify_ship_proof` in `agtoosa/core/lifecycle.py`, `resolve_node` in `agtoosa/graph/query.py`, `index_workspace` in `agtoosa/parser/__init__.py` and 3 more
  - Tests: `test_tsconfig_path_alias_resolution` in `tests/test_enterprise_scanner.py`, `test_ambiguous_symbol_resolution` in `tests/test_symbol_resolution.py`, `test_unambiguous_symbol_resolution` in `tests/test_symbol_resolution.py` and 9 more
- `agtoosa/graph/slice_engine.py`: `_SliceIndex`, `FeatureSliceExtractor`, `_graph_index`
  - Called by: `extract_feature_slice` in `agtoosa/graph/store.py`, `extract_graph_data` in `agtoosa/graph/visualizer.py`
  - Tests: `test_feature_slice_extraction_dev_001` in `tests/test_feature_lens.py`, `test_context_pack_generation` in `tests/test_feature_lens.py`, `test_shared_kernel_detection` in `tests/test_feature_lens.py` and 2 more

## Approval

- 2026-12-30: approved by an agent, on Navid's request to ship (spec ca631e5d23ef), recorded by an agent
