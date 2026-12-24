# DEV-285: Scan fleet, baselines and continuous rescan

> **Cycle:** DEV-285
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

One scan is a snapshot. Teams with many repositories need to compare scans over time, scan several repositories together, and see cross-repo relationships.

---

## 1. Goal Contract

- Outcome: Scans can be scheduled, compared with a baseline, and combined across repositories.
- Success proof: `tests/test_scan_fleet.py` shows a baseline diff, a multi-repo fleet summary, and a cross-repo edge found through federation.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa scan --baseline <scan id>` reports new and resolved cycles, hotspots and coverage changes between two scans.
- **AC-2**: `agtoosa scan fleet <manifest>` scans many repositories with per-repo limits, and builds a federated graph with cross-repo links using the existing federation resolver.
- **AC-3**: A scheduled rescan runs through the maintainer routine with circuit breakers, and posts a digest; it never opens issues or PRs in a scanned repository unless a human enabled it for that repository.
- **AC-4**: A shareable static report (HTML or Markdown) is produced from a scan with citations and no secrets.

## 3. Tasks

- [x] **Task 1.1**: Add scan ids, baselines and diffing (`agtoosa/workflow/scan_diff.py`, `agtoosa scan --baseline`).
- [x] **Task 1.2**: Add the fleet manifest and federation wiring (`agtoosa/workflow/scan_fleet.py`, `agtoosa scan fleet`).
- [x] **Task 1.3**: Add the scheduled rescan, digest and static report export (`agtoosa scan rescan`, `agtoosa/workflow/scan_export.py`, `agtoosa/cli/scan_cmd.py`).
- [x] **Task 1.4**: Tests (`tests/test_scan_fleet.py`): baseline diff, fleet failure of one repo, no-write guarantee.

## 4. Dependencies

DEV-283, DEV-284. Pillar: Pillar 5: AI scanner for other projects.

## 5. Evidence

`tests/test_scan_fleet.py`: baseline diff (AC-1), fleet with a cross-repo edge and a failing repo (AC-2), rescan breaker, digest and no-write guarantee (AC-3), HTML and Markdown report without secrets (AC-4).

The rescan reuses the DEV-251 maintainer planner. It never calls GitHub: a repository gets issue proposals only when its manifest entry sets `file_issues: true` and its open-PR cap is not reached; the scheduler decides whether to act on them.

## Approval

- 2026-12-23: approved by Navid (spec 174fa9a3cd28)
