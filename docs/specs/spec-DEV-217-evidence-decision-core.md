# DEV-217: Evidence decision core — four-state evidence, obligations and guarded completion

> **Cycle:** DEV-217  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#73](https://github.com/sky2464/Agtoosa/issues/73)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

## 1. Goal Contract

- Outcome: every acceptance criterion is an obligation whose state is proven, contradicted, claimed or missing, and a story cannot complete until all are proven.
- Success proof: `agtoosa evidence check DEV-n` exits 0 only when every criterion has a passing recorded run against the current spec.

## 2. Acceptance Criteria

- **AC-1**: A passing recorded command proves a criterion; a failing newest run marks it contradicted.
- **AC-2**: A claim without a run never counts as proof.
- **AC-3**: Evidence recorded against an older spec version reverts the criterion to missing.
- **AC-4**: `agtoosa ship --require-evidence` refuses a story whose obligations are not all proven.

## 3. Tasks

- [x] **Task 1.1**: Evidence ledger and four-state decision (`agtoosa/core/evidence.py`)
- [x] **Task 1.2**: `agtoosa evidence status|run|claim|check`
- [x] **Task 1.3**: Wire guarded completion into `ship --require-evidence`

Tests: `tests/test_evidence.py`. Ledger: `.agtoosa/evidence/<story>.jsonl` (append-only; damaged lines are ignored).
