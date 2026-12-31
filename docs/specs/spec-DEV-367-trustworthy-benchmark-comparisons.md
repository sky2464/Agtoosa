# DEV-367: Trustworthy benchmark comparisons

> **Cycle:** DEV-367  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 3, 4, 9, 14 at 75a561c: Fail strict CI when the base is missing or changed code has no eligible target even with unrelated runnable functions; keep irrelevant changes not applicable; Reject nonfinite thresholds, invalid timings and unusable baselines; distinguish estimated telemetry from measured percentiles; Compare eligible changes against real base revision measurements in CI and report coverage; no comparison must not claim a regression pass.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: Trustworthy benchmark comparisons for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_benchmark_discovery.py -q; python -m pytest tests/test_benchmark_baseline.py -q; python -m pytest tests/test_benchmark.py tests/test_benchmark_baseline.py tests/test_benchmark_discovery.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Fail strict CI when the base is missing or changed code has no eligible target even with unrelated runnable functions; keep irrelevant changes not applicable.
- **AC-2**: Reject nonfinite thresholds, invalid timings and unusable baselines; distinguish estimated telemetry from measured percentiles.
- **AC-3**: Compare eligible changes against real base revision measurements in CI and report coverage; no comparison must not claim a regression pass.

## 3. Tasks

- [x] **Task 1.1**: Do: Fail strict CI when the base is missing or changed code has no eligible target even with unrelated runnable functions; keep irrelevant changes not applicable. Change only: `agtoosa/benchmark/harness.py`, `tests/test_benchmark_discovery.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_benchmark_discovery.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Reject nonfinite thresholds, invalid timings and unusable baselines; distinguish estimated telemetry from measured percentiles. Change only: `agtoosa/benchmark/analyzer.py`, `agtoosa/benchmark/models.py`, `agtoosa/benchmark/baseline.py`, `tests/test_benchmark_baseline.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_benchmark_baseline.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Compare eligible changes against real base revision measurements in CI and report coverage; no comparison must not claim a regression pass. Change only: `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/benchmark/harness.py`, `agtoosa/benchmark/analyzer.py`, `agtoosa/benchmark/models.py`, `agtoosa/benchmark/baseline.py`, `.github/workflows/agtoosa-benchmark.yml`, `tests/test_benchmark.py`, `tests/test_benchmark_baseline.py`, `tests/test_benchmark_discovery.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_benchmark.py tests/test_benchmark_baseline.py tests/test_benchmark_discovery.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: None.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Fail strict CI when the base is missing or changed code has no eligible target even with unrelated runnable functions | 1.1 | — | `agtoosa/benchmark/harness.py`, `tests/test_benchmark_discovery.py` | `python -m pytest tests/test_benchmark_discovery.py -q` | builder | standard |
| WP-2 | Reject nonfinite thresholds | 1.2 | — | `agtoosa/benchmark/analyzer.py`, `agtoosa/benchmark/models.py`, `agtoosa/benchmark/baseline.py`, `tests/test_benchmark_baseline.py` | `python -m pytest tests/test_benchmark_baseline.py -q` | builder | standard |
| WP-3 | Compare eligible changes against real base revision measurements in CI and report coverage | 1.3 | WP-1, WP-2 | `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/benchmark/harness.py`, `agtoosa/benchmark/analyzer.py`, `agtoosa/benchmark/models.py`, `agtoosa/benchmark/baseline.py`, `.github/workflows/agtoosa-benchmark.yml`, `tests/test_benchmark.py`, `tests/test_benchmark_baseline.py`, `tests/test_benchmark_discovery.py` | `python -m pytest tests/test_benchmark.py tests/test_benchmark_baseline.py tests/test_benchmark_discovery.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 4baa572b15f0), recorded by an agent
- 2026-12-31: approved by Perplexity (spec c61b4c7c3ba2), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_benchmark_discovery.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_benchmark_baseline.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_benchmark.py tests/test_benchmark_baseline.py tests/test_benchmark_discovery.py -q` passed (exit 0)
