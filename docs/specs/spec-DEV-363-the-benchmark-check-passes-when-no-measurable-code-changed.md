# DEV-363: The benchmark check passes when no measurable code changed

> **Cycle:** DEV-363  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: A pull request that changes no code the benchmark can time passes the strict check and says why nothing was timed.
- Success proof: python -m pytest tests/test_benchmark.py -q passes, and agtoosa ci benchmark --strict exits 0 on a branch that changes only Markdown.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa ci benchmark --strict` exits 0 with the verdict NOT_APPLICABLE when the diff against the base has changed files and none of them is measurable Python source; text, JSON and the comment say nothing was timed.
- **AC-2**: Strict mode still exits 1 when measurable source changed and no measurement was valid, when a measurement failed, on a regression, and when the base cannot be compared.

## 3. Tasks

- [x] **Task 1.1**: Do: record in `discover_targets` that no changed file is measurable source, return no targets then, and report the verdict NOT_APPLICABLE. Change only: `agtoosa/benchmark/harness.py`, `agtoosa/benchmark/models.py`, `agtoosa/cli/lifecycle_cmd.py`, `docs/power-users.md`, `tests/test_benchmark.py`. Leave alone: thresholds, baselines and the verdict for unsupported targets (DEV-356). Test: a real git repository with a docs-only, a tests-only, a source and an unreadable base diff. Done when: `python -m pytest tests/test_benchmark.py -q` passes. (AC-1, AC-2)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/benchmark/harness.py`: `discover_targets`, `_is_safe_target`, `_resolve_callable`
  - Called by: `cmd_ci_benchmark` in `agtoosa/cli/lifecycle_cmd.py`, `cmd_benchmark_run` in `agtoosa/cli/lifecycle_cmd.py`, `cmd_benchmark_snapshot` in `agtoosa/cli/lifecycle_cmd.py` and 1 more
  - Tests: none found
- `agtoosa/cli/lifecycle_cmd.py`: `_report_github_verdict`, `cmd_ci_benchmark`, `cmd_benchmark_context`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cli_ci_benchmark_and_run` in `tests/test_benchmark.py`, `test_lifecycle_review_persists_metadata` in `tests/test_playbook_sync.py`, `test_cmd_ci_check_29` in `tests/test_verified_cli_b.py`
- `agtoosa/benchmark/models.py`: `RegressionComparison`, `valid_count`, `is_valid`
  - Called by: `analyze` in `agtoosa/benchmark/analyzer.py`, `run_benchmark` in `agtoosa/benchmark/harness.py`
  - Tests: `test_benchmark_models_and_markdown` in `tests/test_benchmark.py`, `test_baseline_store_persistence` in `tests/test_benchmark.py`, `test_regression_analyzer` in `tests/test_benchmark.py` and 2 more
- `agtoosa/parser/scanner.py`: `scan_workspace_report`
  - Called by: `run_scan` in `agtoosa/workflow/scan.py`
  - Tests: `test_hostile_tree_is_skipped_with_counted_reasons` in `tests/test_scan_safety.py`, `test_symlink_loop_terminates` in `tests/test_scan_safety.py`, `test_limits_stop_the_scan_and_say_why` in `tests/test_scan_safety.py`
- `agtoosa/review/intelligence.py`: `diff_against_git`, `check_blast_radius`
  - Called by: `audit` in `agtoosa/review/guard.py`
  - Tests: `test_blast_radius_warning` in `tests/test_intelligence.py`, `test_widely_used_code_is_counted_by_the_callers_of_its_functions` in `tests/test_intelligence.py`, `test_most_used_code_is_listed_first` in `tests/test_intelligence.py` and 1 more

## Approval

- 2026-12-31: approved by Navid (spec d3ee0dc957de), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_benchmark.py -q` passed (exit 0)
