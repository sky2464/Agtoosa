# DEV-404: Show code the benchmark cannot time as a notice

> **Cycle:** DEV-404  
> **Status:** Build-ready  
> **Target version:** 0.1.3  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: The performance check is red only for a slowdown, a failed measurement or a base it cannot verify
- Success proof: Tests of the strict check on branches with nothing it can time, a slowdown and a missing base

## 2. Acceptance Criteria

- **AC-1**: When the base is verified and no changed code could be timed or compared, the strict check passes with the verdict NOT_MEASURED and says no slowdown was ruled out
- **AC-2**: A slowdown, a failed measurement and a base that cannot be verified still fail the strict check

## 3. Tasks

- [x] **Task 1.1**: Do: Report NOT_MEASURED when a verified base gives nothing to compare. Change only: `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/benchmark/models.py`, `tests/test_benchmark.py`, `tests/test_benchmark_discovery.py`, `docs/power-users.md`. Leave alone: the timing rules and the local baseline. Test: unsupported, unindexed and incompatible code pass; a slowdown, a failure and a missing base fail. Done when: `python -m pytest -q tests/test_benchmark.py tests/test_benchmark_discovery.py` passes. Criteria: AC-1, AC-2.

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/cli/lifecycle_cmd.py`: `_report_github_verdict`, `cmd_benchmark_snapshot`, `cmd_ci_benchmark`
  - Called by: `dispatch` in `agtoosa/cli/commands/quality.py`
  - Tests: `_ci_on_branch` in `tests/test_benchmark.py`, `test_cli_ci_benchmark_and_run` in `tests/test_benchmark.py`, `check` in `tests/test_benchmark_discovery.py`
- `agtoosa/benchmark/models.py`: `BenchmarkReport`, `BenchmarkResult`, `RegressionComparison`
  - Called by: `analyze` in `agtoosa/benchmark/analyzer.py`, `run_benchmark` in `agtoosa/benchmark/harness.py`
  - Tests: `test_benchmark_models_and_markdown` in `tests/test_benchmark.py`, `test_baseline_store_persistence` in `tests/test_benchmark.py`, `test_regression_analyzer` in `tests/test_benchmark.py` and 2 more
- `agtoosa/workflow/delivery_verdict.py`: `verify_delivery`, `_check_result`, `DeliveryVerdict`
  - Called by: `_verify` in `agtoosa/workflow/verified_loop.py`
  - Tests: `verdict` in `tests/test_delivery_verdict.py`, `test_no_vacuous_acceptance` in `tests/test_delivery_verdict.py`
- `agtoosa/benchmark/claims.py`: `check_benchmarks`, `measured_values`, `check`
  - Called by: nothing outside this file
  - Tests: `test_ac3_committed_benchmarks_match_reports_and_ledger` in `tests/test_benchmark_claims.py`, `test_ac3_edited_number_is_drift` in `tests/test_benchmark_claims.py`, `test_ac3_stale_ledger_value_is_drift` in `tests/test_benchmark_claims.py` and 4 more
- `agtoosa/benchmark/baseline.py`: `BenchmarkBaselineStore`, `load_baseline`, `usable_baseline`
  - Called by: `__init__` in `agtoosa/benchmark/analyzer.py`, `analyze` in `agtoosa/benchmark/analyzer.py`, `_confirm_slower` in `agtoosa/benchmark/harness.py` and 4 more
  - Tests: `test_baseline_store_persistence` in `tests/test_benchmark.py`, `test_baseline_store_seed_from_telemetry` in `tests/test_benchmark.py`, `test_strict_ci_classifies_measurements_before_comparison` in `tests/test_benchmark.py` and 4 more

## Approval

- 2026-12-31: approved by Navid (spec dff4581a207d), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_benchmark.py tests/test_benchmark_discovery.py` passed (exit 0)
