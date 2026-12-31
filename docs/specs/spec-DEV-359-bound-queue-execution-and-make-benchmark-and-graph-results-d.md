# DEV-359: Bound queue execution and make benchmark and graph results deterministic

> **Cycle:** DEV-359  
> **Status:** Build-ready  
> **Target version:** 0.0.8  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The CLI drained claims serially. Zero iterations raised IndexError and a shared weak final hop defeated the documented path tie-break.

### Asked and answered

- **Q1**: How should the findings be organized? — **Answer:** A (six focused specifications).
- **Q2**: Which release should include the fixes? — **Answer:** B (critical and high in 0.0.7, medium and low in 0.0.8).

### Assumptions

- Keep one release per story. Retain integrated fixes and verify them rather than duplicating work.

## 1. Goal Contract

- Outcome: Operators receive truthful batch outcomes, repeatable path selection and predictable benchmark behavior.
- Success proof: python -m pytest tests/test_ops.py tests/test_benchmark.py tests/test_path_confidence.py -q passes with a regression case per finding and recorded CLI outcomes where applicable.

## 2. Acceptance Criteria

- **AC-1**: F-12: With cap 2 two independent tasks overlap, a third waits, cap 1 stays serial, and a rate-limit pause blocks new claims without losing in-flight completions.
- **AC-2**: F-13: Queue run exits 1 for terminal failures in this drain and 0 for a successful drain or no work. Paused work is labeled separately; prior failures do not poison later success.
- **AC-3**: F-14: Zero and negative iterations are rejected before target execution with a CLI usage error and a library ValueError. One iteration produces a sample.
- **AC-4**: F-15: For S-A-C-T with weights 0.6,1,0.3 and S-B-C-T with 1,1,0.3 the result is S-A-C-T at 0.3 in either insertion order. Shorter paths still win.
- **AC-5**: F-22: Tracing is still active after benchmarking when initially active and off when initially off, including raised measurements. Caller traces are not reset.

## 3. Tasks

- [x] **Task 1.1**: Do: Use bounded workers with atomic claims and completion cleanup. Test barriers rather than sleeps, competing drains, executor exceptions and pause recovery. Change only: `agtoosa/workflow/run_queue.py`, `tests/test_ops.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-359 AC-1 in the regression test. Done when: `python -m pytest tests/test_ops.py -q` passes and the stated outcome is demonstrated (AC-1).
- [x] **Task 1.2**: Do: Aggregate distinct outcomes, not attempts. Preserve the existing count interface for callers and test retry success, exhausted retries, mixed batches and paused work in text and JSON. Change only: `agtoosa/workflow/run_queue.py`, `agtoosa/cli/ops_cmds.py`, `docs/operations.md`, `tests/test_ops.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-359 AC-2 in the regression test. Done when: `python -m pytest tests/test_ops.py -q` passes and the stated outcome is demonstrated (AC-2).
- [x] **Task 1.3**: Do: Validate at parsing and harness entry before warmup; test invalid calls do not invoke the target or save data. Change only: `agtoosa/benchmark/harness.py`, `agtoosa/cli/main.py`, `tests/test_benchmark.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-359 AC-3 in the regression test. Done when: `python -m pytest tests/test_benchmark.py -q` passes and the stated outcome is demonstrated (AC-3).
- [x] **Task 1.4**: Do: Resolve ties on complete shortest paths, using a bounded second pass at the winning confidence. Test convergence, cycles, depth limits, weakest hop and plain and JSON results. Change only: `agtoosa/graph/query.py`, `tests/test_path_confidence.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-359 AC-4 in the regression test. Done when: `python -m pytest tests/test_path_confidence.py -q` passes and the stated outcome is demonstrated (AC-4).
- [x] **Task 1.5**: Do: Track tracing ownership and restore in finally without resetting a shared peak. Test both starting states and document unavailable isolated peaks. Change only: `agtoosa/benchmark/harness.py`, `tests/test_benchmark.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-359 AC-5 in the regression test. Done when: `python -m pytest tests/test_benchmark.py -q` passes and the stated outcome is demonstrated (AC-5).

## 4. Dependencies

- Start after DEV-356 and DEV-357. Preserve regression thresholds, confidence weights, queue ownership and workspace handling.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Worker cap | 1.1 | — | `agtoosa/workflow/run_queue.py`, `tests/test_ops.py` | `python -m pytest tests/test_ops.py -q` | builder | standard |
| WP-2 | Drain status | 1.2 | WP-1 | `agtoosa/workflow/run_queue.py`, `agtoosa/cli/ops_cmds.py`, `docs/operations.md`, `tests/test_ops.py` | `python -m pytest tests/test_ops.py -q` | builder | standard |
| WP-3 | Iterations | 1.3 | — | `agtoosa/benchmark/harness.py`, `agtoosa/cli/main.py`, `tests/test_benchmark.py` | `python -m pytest tests/test_benchmark.py -q` | builder | standard |
| WP-4 | Path tie | 1.4 | — | `agtoosa/graph/query.py`, `tests/test_path_confidence.py` | `python -m pytest tests/test_path_confidence.py -q` | builder | standard |
| WP-5 | Tracing lifecycle | 1.5 | WP-3 | `agtoosa/benchmark/harness.py`, `tests/test_benchmark.py` | `python -m pytest tests/test_benchmark.py -q` | builder | standard |

## 5. Verify

- `python -m pytest tests/test_ops.py tests/test_benchmark.py tests/test_path_confidence.py -q`
- `python -m agtoosa review --strict`

## Rollout

- Release in 0.0.8 after the focused suites pass. Respect workspace boundaries, redact diagnostics and test in disposable fixtures. Revert only the affected change if a valid workflow regresses.

## Integration notes

- `cmd_queue` consumes the drain count. Keep `find_path` compatible with plain and confidence-aware callers in `tests/test_path_confidence.py`.

## Approval

- 2026-12-30: approved by Perplexity Computer (spec a7dd30c76589), recorded by an agent

## Evidence

- 2026-12-30 Task 1.1: `python -m pytest tests/test_ops.py -q` passed (exit 0)
- 2026-12-30 Task 1.2: `python -m pytest tests/test_ops.py -q` passed (exit 0)
- 2026-12-30 Task 1.3: `python -m pytest tests/test_benchmark.py -q` passed (exit 0)
- 2026-12-30 Task 1.4: `python -m pytest tests/test_path_confidence.py -q` passed (exit 0)
- 2026-12-30 Task 1.5: `python -m pytest tests/test_benchmark.py -q` passed (exit 0)
