# DEV-220: Resolve defects Ag2sa reproduced in AgToosa and Agtoosa2

> **Cycle:** DEV-220  
> **Status:** ✅ Done  
> **Type:** story  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- Outcome: Shipping, incremental indexing, ambiguous name resolution and benchmark failure reporting return honest deterministic results.
- Success proof: `tests/test_ag2sa_regressions.py` passes and covers the four reproduced defect cases.

## 2. Acceptance Criteria

- **AC-1**: Incremental indexing returns the same stored graph as a clean rebuild after a changed or deleted file, and `resolve_node` rejects ambiguous names when `allow_ambiguous=False`.
- **AC-2**: The benchmark reports an all-failing run as failed and the ship command refuses a story that has neither tasks nor a recorded done status.

## 3. Tasks

- [x] **Task 1.1**: Fix the four defects in the indexer, resolver, benchmark harness and ship lifecycle with regression tests.

## 4. Dependencies

DEV-001 native graph, DEV-009 incremental sync and DEV-032 benchmarking CI.

## 5. Delivered

Tests: tests/test_ag2sa_regressions.py.
