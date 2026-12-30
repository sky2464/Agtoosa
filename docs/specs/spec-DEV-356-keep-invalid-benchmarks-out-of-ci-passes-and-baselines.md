# DEV-356: Keep invalid benchmarks out of CI passes and baselines

> **Cycle:** DEV-356  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The analyzer returned PASSED for failed and unsupported results, and both were saved as baselines.

### Asked and answered

- **Q1**: How should the findings be organized? — **Answer:** A (six focused specifications).
- **Q2**: Which release should include the fixes? — **Answer:** B (critical and high in 0.0.7, medium and low in 0.0.8).

### Assumptions

- Each story targets one release. Independent fixes have separate work packages. A finding already resolved in the integrated tree needs verification, not a second implementation.

## 1. Goal Contract

- Outcome: CI reports invalid measurements separately from regressions and preserves the last valid timing.
- Success proof: python -m pytest tests/test_benchmark.py -q passes with a regression case per finding and recorded CLI outcomes where applicable.

## 2. Acceptance Criteria

- **AC-1**: F-02: Strict CI exits nonzero for any failed measurement or zero valid measurements. Unsupported targets are counted separately, never as passes. Mixed valid and unsupported results compare only valid timings; real regressions still fail.
- **AC-2**: F-05: Saving failed or unsupported results never replaces valid samples or creates invalid rows. An all-invalid save leaves the baseline byte-identical and reports zero updates.

## 3. Tasks

- [x] **Task 1.1**: Do: Classify before comparison and propagate explicit failed or inconclusive results into text, JSON and strict exit codes. Test all-failed, empty, unsupported, mixed, new symbol and regression fixtures. Change only: `agtoosa/benchmark/analyzer.py`, `agtoosa/benchmark/models.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_benchmark.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-356 AC-1 in the regression test. Done when: `python -m pytest tests/test_benchmark.py -q` passes and the stated outcome is demonstrated (AC-1).
- [x] **Task 1.2**: Do: Filter at the shared persistence boundary for CI, run and snapshot; retain prior rows and report saved and skipped counts. Test mixed and all-invalid saves with and without a prior baseline. Change only: `agtoosa/benchmark/baseline.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_benchmark.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-356 AC-2 in the regression test. Done when: `python -m pytest tests/test_benchmark.py -q` passes and the stated outcome is demonstrated (AC-2).

## 4. Dependencies

- Independent of verification changes. Preserve existing thresholds and successful comparison fields; keep shared parser edits out of this story.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Benchmark verdict | 1.1 | — | `agtoosa/benchmark/analyzer.py`, `agtoosa/benchmark/models.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_benchmark.py` | `python -m pytest tests/test_benchmark.py -q` | builder | standard |
| WP-2 | Baseline persistence | 1.2 | WP-1 | `agtoosa/benchmark/baseline.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_benchmark.py` | `python -m pytest tests/test_benchmark.py -q` | builder | standard |

## 5. Verify

- `python -m pytest tests/test_benchmark.py -q`
- `python -m agtoosa review --strict`

## Rollout

- Ship with 0.0.7 only after regression checks pass. Compare with the integrated branch before editing; if already fixed, retain the test and record the passing result instead of duplicating code.
- Use disposable fixtures, respect workspace boundaries and redact diagnostic output. Keep historical records intact. Revert the affected change if existing valid workflows regress.

## Integration notes

- `cmd_ci_benchmark` and `cmd_benchmark_run` share the analyzer and baseline store. Extend `tests/test_benchmark.py` at both CLI and model levels.

## Approval

- 2026-12-30: approved by Perplexity Computer (spec ba261e1d7848), recorded by an agent

## Evidence

- 2026-12-30 Task 1.1: `python -m pytest tests/test_benchmark.py -q` passed (exit 0)
- 2026-12-30 Task 1.2: `python -m pytest tests/test_benchmark.py -q` passed (exit 0)
