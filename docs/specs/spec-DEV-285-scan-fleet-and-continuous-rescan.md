# DEV-285: Scan fleet, baselines and continuous rescan

> **Cycle:** DEV-285
> **Status:** Planned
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

- [ ] **Task 1.1**: Add scan ids, baselines and diffing.
- [ ] **Task 1.2**: Add the fleet manifest and federation wiring.
- [ ] **Task 1.3**: Add the scheduled rescan, digest and static report export.
- [ ] **Task 1.4**: Tests: baseline diff, fleet failure of one repo, no-write guarantee.

## 4. Dependencies

DEV-283, DEV-284. Pillar: Pillar 5: AI scanner for other projects.

## 5. Evidence

None yet.
