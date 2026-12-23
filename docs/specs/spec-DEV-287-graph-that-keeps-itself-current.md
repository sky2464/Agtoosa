# DEV-287: Graph that keeps itself current

> **Cycle:** DEV-287  
> **Status:** ✅ Shipped  
> **Type:** story  
> **Epic:** [EPIC-005](epic-005-one-connected-product.md)

---

## Problem Statement

Indexing is incremental, but it runs only through `graph build`, git hooks or a watcher. Between those, a read command can answer from an old snapshot without saying so.

---

## 1. Goal Contract

- Outcome: Nobody has to remember to rebuild the graph: read commands bring it up to date first, or say how stale it is.
- Success proof: `tests/test_auto_refresh.py` edits a file, runs a read command with no build and sees the new symbol; the no-change overhead is recorded as evidence.

## 2. Acceptance Criteria

- **AC-1**: After a source file is added, edited, renamed or deleted, `agtoosa query`, `graph impact`, `context compile`, `next` and the MCP read tools return results that include the change without a separate `graph build`.
- **AC-2**: When more than 200 files changed or the refresh passes 2 seconds, the command answers from the last complete snapshot and prints the number of stale files.
- **AC-3**: When a changed file fails to parse, its previous graph data is kept and the reply names the file.
- **AC-4**: With no changed files, the check adds at most 200 ms on this repository, measured as the median of 10 runs and recorded in the evidence section.
- **AC-5**: When two processes read at once, only one refreshes and neither fails with a database lock error; a lock left by an ended process is reclaimed.
- **AC-6**: `--no-refresh` skips the check, read-only scan graphs never refresh, and a workspace without a graph prints the one command that creates it.

## 3. Tasks

- [x] **Task 1.1**: Add the changed-file check with tests for add, edit, rename and delete (AC-1).
- [x] **Task 1.2**: Add the time-limited refresh with a single-writer lock and the stale label (AC-2, AC-5).
- [x] **Task 1.3**: Keep and report previous data for files that fail to parse (AC-3).
- [x] **Task 1.4**: Call the refresh from the CLI read commands and add `--no-refresh` (AC-1, AC-6).
- [x] **Task 1.5**: Call the refresh from the MCP read tools and exclude scan graphs (AC-1, AC-6).
- [x] **Task 1.6**: Measure the no-change overhead and record it (AC-4).

### Files

- `agtoosa/workflow/auto_refresh.py` (new), `agtoosa/review/freshness.py`, `agtoosa/graph/store.py`
- `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`, `agtoosa/cli/next_cmd.py`, `agtoosa/cli/main.py`, `agtoosa/mcp/server.py`
- `tests/test_auto_refresh.py` (new)

### Design notes

- Reuse the stored fingerprints and one freshness function shared with `graph verify`; do not add a second copy of the hash loop.
- Compare size and modified time first and hash only files that differ. `graph verify` and the review gate keep the full hash check.
- Logging: a refresh logs duration, changed-file count, failed-file count and outcome, locally and without source text.

### Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Workspace files to index | Tampering: a link or path outside the workspace is indexed | Refresh uses the existing scanner and its workspace-boundary checks |
| Read command to database | Denial of service: a crashed writer leaves a lock, or a large change stalls reads | Lock names its process and is reclaimed when that process has ended; limits in AC-2 |
| Changed files to reply | Information disclosure: a sensitive file name or content is shown | Existing sensitive-file exclusions and redaction apply |
| Lock owner | Spoofing: a reused process id looks like the writer | The lock stores process id and start time |
| Refresh history | Repudiation: not applicable, derived data that can be rebuilt | Outcome is logged |
| Refresh rights | Elevation of privilege: not applicable, files are parsed and never run | No code from the workspace is executed |

## 4. Dependencies

- The merge of `fix/critical-review-findings`, which adds `agtoosa/review/freshness.py`.
- DEV-286 (delivered), so a refresh does not trigger slow ranking.

## Approval

- 2026-12-23: approved by Navid (spec 68746eafd141)

## Evidence

- 2026-12-23 Task 1.1: `.venv/bin/python -m pytest -q tests/test_auto_refresh.py` passed (exit 0)
- 2026-12-23 Task 1.2: `.venv/bin/python -m pytest -q tests/test_auto_refresh.py` passed (exit 0)
- 2026-12-23 Task 1.3: `.venv/bin/python -m pytest -q tests/test_auto_refresh.py tests/test_findings_and_verify.py tests/test_gate_truth.py tests/test_verified_workflow_f.py tests/test_index_fault_tolerance.py` passed (exit 0)
- 2026-12-23 Task 1.4: `.venv/bin/python -m pytest -q tests/test_auto_refresh.py tests/test_next_router.py tests/test_project_graph.py tests/test_query.py tests/test_verified_cli_a.py tests/test_graph_contract.py` passed (exit 0)
- 2026-12-23 Task 1.5: `.venv/bin/python -m pytest -q tests/test_auto_refresh.py tests/test_mcp.py tests/test_mathematical_mcp.py` passed (exit 0)
- 2026-12-23 Task 1.6: on this repository with no changed files, 10 timed `refresh_for_read(..., announce=False)` runs had median 124.92 ms (range 122.29-129.06 ms), under the 200 ms AC-4 limit; `changed_files` alone had median 119.44 ms.
- 2026-12-23 Task 1.6: `.venv/bin/python -m pytest -q tests/test_auto_refresh.py tests/test_security.py tests/test_scan_safety.py tests/test_scan.py tests/test_enterprise_scanner.py tests/test_verified_security_a.py tests/test_mcp.py` passed (exit 0)
- 2026-12-23 Task 1.3 and 1.6 also changed `agtoosa/core/security.py` and `agtoosa/workflow/receipts.py`, listed here as part of this story.
