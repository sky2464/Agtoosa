# DEV-357: Prevent duplicate queue recovery and honor the workspace

> **Cycle:** DEV-357  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Recovery reclaimed a live ten-hour job at hour seven. The queue executor did not set its working directory.

### Asked and answered

- **Q1**: How should the findings be organized? — **Answer:** A (six focused specifications).
- **Q2**: Which release should include the fixes? — **Answer:** B (critical and high in 0.0.7, medium and low in 0.0.8).

### Assumptions

- Each story targets one release. Independent fixes have separate work packages. A finding already resolved in the integrated tree needs verification, not a second implementation.

## 1. Goal Contract

- Outcome: A worker retains its live job and executes it in the project selected by the caller.
- Success proof: python -m pytest tests/test_ops.py -q passes with a regression case per finding and recorded CLI outcomes where applicable.

## 2. Acceptance Criteria

- **AC-1**: F-03: A live ten-hour job is still running at hour seven after status and recovery. Two recoverers reclaim a dead owner once; a late finish from its old claim cannot overwrite the new result.
- **AC-2**: F-08: With -C targeting a second directory, the child reads and writes only its relative fixture there. The parent working directory is unchanged on success, timeout and launch failure.

## 3. Tasks

- [x] **Task 1.1**: Do: Bind completion to a claim generation and owner identity. Respect per-job timeouts without reissuing work to a second live worker. Test legacy records, time jumps and dead workers using a fake clock. Change only: `agtoosa/workflow/run_queue.py`, `tests/test_ops.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-357 AC-1 in the regression test. Done when: `python -m pytest tests/test_ops.py -q` passes and the stated outcome is demonstrated (AC-1).
- [x] **Task 1.2**: Do: Pass the resolved workspace as the child working directory without global directory changes. Test two roots with spaces, default invocation and a missing target using temporary fixtures. Change only: `agtoosa/cli/ops_cmds.py`, `docs/operations.md`, `tests/test_ops.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-357 AC-2 in the regression test. Done when: `python -m pytest tests/test_ops.py -q` passes and the stated outcome is demonstrated (AC-2).

## 4. Dependencies

- Retain DEV-249 retry and pause semantics and the Windows persistence behavior in 969de50. No parallel execution change in this release.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Claim ownership | 1.1 | — | `agtoosa/workflow/run_queue.py`, `tests/test_ops.py` | `python -m pytest tests/test_ops.py -q` | builder | standard |
| WP-2 | Workspace execution | 1.2 | WP-1 | `agtoosa/cli/ops_cmds.py`, `docs/operations.md`, `tests/test_ops.py` | `python -m pytest tests/test_ops.py -q` | builder | standard |

## 5. Verify

- `python -m pytest tests/test_ops.py -q`
- `python -m agtoosa review --strict`

## Rollout

- Ship with 0.0.7 only after regression checks pass. Compare with the integrated branch before editing; if already fixed, retain the test and record the passing result instead of duplicating code.
- Use disposable fixtures, respect workspace boundaries and redact diagnostic output. Keep historical records intact. Revert the affected change if existing valid workflows regress.

## Integration notes

- `cmd_queue` calls recovery before status and execution. Exercise both entry paths in `tests/test_ops.py`.

## Approval

- 2026-12-30: approved by Perplexity Computer (spec c3a104c4f643), recorded by an agent

## Evidence

- 2026-12-30 Task 1.1: `python -m pytest tests/test_ops.py -q` passed (exit 0)
- 2026-12-30 Task 1.2: `python -m pytest tests/test_ops.py -q` passed (exit 0)
