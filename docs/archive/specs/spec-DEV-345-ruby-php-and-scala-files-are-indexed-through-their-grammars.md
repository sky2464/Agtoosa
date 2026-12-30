# DEV-345: Ruby, PHP and Scala files are indexed through their grammars

> **Cycle:** DEV-345  
> **Status:** ✅ Shipped  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** quick

---

## Why this spec

- DEV-320 added `parse_declarations` for ten languages, but only tests called it. Indexing a small PHP and a small Scala file on 2026-12-29 recorded just the file, and Ruby used regex.
- DEV-320 shipped in PR 277 before the fix was merged, so its archived spec cannot own this change.
- Navid chose to connect the languages and to land the fix as a follow-up (2026-12-29 and 2026-12-30). An agent wrote this spec; Navid was not interviewed.
- Navid approved this spec as DEV-342 and again as DEV-343 on 2026-12-30. Other stories took those numbers, and then DEV-344, on main at the same time, so it is now DEV-345. The approval was given under the old number and was not copied to this one.

## 1. Goal Contract

- Outcome: agtoosa graph build records classes, functions and imports from Ruby, PHP and Scala files, and says truthfully when a grammar is missing.
- Success proof: python -m pytest tests/test_grammar_adapters.py tests/test_graph_quality_eval.py -q passes.

## 2. Acceptance Criteria

- **AC-1**: With its grammar installed, indexing a workspace records the classes, functions and imports of .rb, .php and .scala files, ignores declarations inside comments, and keeps Ruby inherits and mixes_in edges.
- **AC-2**: Without the grammar, Ruby falls back to regex, and PHP and Scala record only the file; the capability registry reports regex_fallback for Ruby and unavailable for PHP and Scala.
- **AC-3**: Each of the three languages has a hand-labelled sample in the trusted corpus, scored when its grammar is installed, and CI installs the four grammars DEV-320 added.
- **AC-4**: A graph built by the previous parser version re-reads unchanged files on the next build.

## 3. Tasks

- [x] **Task 1.1**: Do: send the three languages through parse_declarations while indexing, register them as capability families and raise the parser version. Change only: `agtoosa/parser/polyglot_parser.py`, `agtoosa/parser/grammar_adapters.py`, `agtoosa/parser/capabilities.py`, `agtoosa/parser/__init__.py`, `tests/test_grammar_adapters.py`. Leave alone: other languages' extraction. Test: index one real file per language, with and without its grammar. Done when: `python -m pytest tests/test_grammar_adapters.py -q` passes. (AC-1, AC-2, AC-4)
- [x] **Task 1.2**: Do: add labelled samples and install the grammars in CI. Change only: `tests/fixtures/trusted_graph/gold.json`, `tests/test_graph_quality_eval.py`, `.github/workflows/pytest.yml`. Test: the corpus evaluation. Done when: `python -m pytest tests/test_graph_quality_eval.py -q` passes. (AC-3)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/parser/grammar_adapters.py`: `parse_declarations`, `parse_js_ts_declarations`, `parse_shell`
  - Called by: `parser_signature` in `agtoosa/parser/__init__.py`, `get_summary` in `agtoosa/parser/capabilities.py`, `parse` in `agtoosa/parser/js_ts_parser.py` and 4 more
  - Tests: `test_unavailable_grammar_falls_back_and_reports_regex` in `tests/test_grammar_adapters.py`, `test_go_receiver_methods_are_qualified_and_contained` in `tests/test_grammar_adapters.py`, `test_malformed_go_does_not_crash` in `tests/test_grammar_adapters.py` and 23 more
- `agtoosa/parser/polyglot_parser.py`: `_parse_ruby`, `_parse_grammar_only`, `PolyglotParser`
  - Called by: `__init__` in `agtoosa/parser/__init__.py`
  - Tests: `test_go_scope_fixture` in `tests/test_evaluation_fixtures.py`, `test_unavailable_grammar_falls_back_and_reports_regex` in `tests/test_grammar_adapters.py`, `test_kotlin_parser_keeps_imports_and_uses_grammar_symbols` in `tests/test_grammar_adapters.py` and 10 more
- `agtoosa/parser/capabilities.py`: `ParserCapabilityRegistry`, `LanguageCapability`, `ParseResult`
  - Called by: `run_scan` in `agtoosa/workflow/scan.py`
  - Tests: `test_python_scope_fixture` in `tests/test_evaluation_fixtures.py`, `test_typescript_scope_fixture` in `tests/test_evaluation_fixtures.py`, `test_go_scope_fixture` in `tests/test_evaluation_fixtures.py` and 4 more
- `agtoosa/parser/__init__.py`: `index_workspace`
  - Called by: `cmd_graph_build` in `agtoosa/cli/graph_cmd.py`, `cmd_benchmark_context` in `agtoosa/cli/lifecycle_cmd.py`, `run_scan` in `agtoosa/workflow/scan.py` and 1 more
  - Tests: `_workspace` in `tests/test_answer_surface_parity.py`, `build` in `tests/test_auto_refresh.py`, `test_read_only_and_scan_graphs_never_refresh` in `tests/test_auto_refresh.py` and 32 more
- `scripts/evaluate_graph_quality.py`: `_missing_grammar`
  - Called by: nothing outside this file
  - Tests: none found

## Evidence

- 2026-12-30 Task 1.1: `python -m pytest tests/test_grammar_adapters.py -q` passed (exit 0)
- 2026-12-30 Task 1.2: `python -m pytest tests/test_graph_quality_eval.py -q` passed (exit 0)
