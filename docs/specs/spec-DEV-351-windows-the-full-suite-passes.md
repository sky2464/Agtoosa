# DEV-351: Windows: the full suite passes

> **Cycle:** DEV-351  
> **Status:** Planned  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- On PR #296 the windows-latest job ran 2,237 passing and 87 failing tests (run 52790915193). Most failures compare a path with `\\` against one with `/` (graph, scan_fleet, intake, onboard, existing_project), then CRLF sizes (auto_refresh, offboard), `os.mkfifo` (scan_safety), symlinks (hook_guard), Studio writes answering 409, prune and repair rollback, and the release checksum test.

### Asked and answered

- **Q1**: 87 Windows tests still fail after DEV-325; keep fixing in that PR, split into a new story, or pause? — **Answer:** "Split into a new story" (Navid, 2026-12-30)
- **Q2**: Two PRs built DEV-325; which goes forward? — **Answer:** "Merge both into one" (Navid, 2026-12-30)

### Assumptions

- No test is skipped on Windows only to get green; a test of a POSIX-only call may skip where the call does not exist.

## 1. Goal Contract

- Outcome: The full test suite is green on the windows-latest CI job, so Windows users get the same behavior as macOS and Linux.
- Success proof: the Windows (full suite, no grammars) job in .github/workflows/pytest.yml passes

## 2. Acceptance Criteria

- **AC-1**: Paths that Agtoosa stores, prints or compares (graph nodes, scan and fleet reports, onboard and intake file lists, spec links) use forward slashes on Windows too, so python files are indexed and linked as on macOS and Linux.
- **AC-2**: Files written with LF keep LF on Windows where Agtoosa hashes, sizes or compares them (fingerprints, offboard restore, migrate revert).
- **AC-3**: POSIX-only calls (os.mkfifo, symlinks without privilege, sh hooks) are guarded or have a Windows path, and their tests run where the call exists instead of failing.
- **AC-4**: Studio write requests, prune, repair rollback and the release checksum test behave the same on Windows.
- **AC-5**: The windows-latest job is green with no test skipped only to get green.

## 3. Tasks

- [ ] **Task 1.0**: Read and write every test text file as UTF-8; later, open the dispatch guard file as UTF-8, so Windows (cp1252) does not change the text. Change only: `tests/`, `agtoosa/workflow/dispatch_recovery.py`. Test: `python -m pytest tests/test_windows_portability.py -q`. (AC-2)
- [ ] **Task 1.1**: Change only: `agtoosa/`, `tests/`, `.github/workflows/pytest.yml`. Use forward-slash relative paths everywhere Agtoosa records a path; fix the graph, scan, fleet, onboard, intake and spec-link failures. (AC-1)
- [ ] **Task 1.2**: Keep LF where content is hashed or compared. (AC-2)
- [ ] **Task 1.3**: Guard POSIX-only calls. (AC-3)
- [ ] **Task 1.4**: Fix the Studio, prune, repair and release checksum failures. (AC-4)
- [ ] **Task 1.5**: Make the Windows job green. (AC-5)

## 4. Dependencies

- DEV-325 (shipped): the Windows job and the first fixes.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.
This list may be out of date: The knowledge graph was built by a different parser version or configuration. Run `agtoosa graph build`.

- `agtoosa/parser/scanner.py`: `scan_workspace_report`
  - Called by: `run_scan` in `agtoosa/workflow/scan.py`
  - Tests: `test_hostile_tree_is_skipped_with_counted_reasons` in `tests/test_scan_safety.py`, `test_symlink_loop_terminates` in `tests/test_scan_safety.py`, `test_limits_stop_the_scan_and_say_why` in `tests/test_scan_safety.py`
- `agtoosa/graph/store.py`: `get_fingerprint_records`, `_migrate`, `_fingerprint_rows`
  - Called by: `seed_from_telemetry` in `agtoosa/benchmark/baseline.py`, `discover_targets` in `agtoosa/benchmark/harness.py`, `_get_services` in `agtoosa/c4/generator.py` and 96 more
  - Tests: `symbols` in `tests/test_auto_refresh.py`, `test_fingerprint_record_carries_size_and_old_records_still_work` in `tests/test_auto_refresh.py`, `test_mcp_scan_graph_never_refreshes` in `tests/test_auto_refresh.py` and 47 more
- `agtoosa/workflow/scan_fleet.py`: `build_fleet_graph`, `maintainer_manifest`, `run_fleet`
  - Called by: `_subcommand` in `agtoosa/cli/scan_cmd.py`
  - Tests: `test_baseline_missing_scan_is_a_clear_failure_and_truncation_is_flagged` in `tests/test_scan_fleet.py`, `test_fleet_finds_cross_repo_call_through_federation` in `tests/test_scan_fleet.py`, `test_one_failing_repo_does_not_stop_the_fleet_and_limits_are_per_repo` in `tests/test_scan_fleet.py` and 7 more
- `agtoosa/graph/web/js/feature_lens.js`: `_restoreFullGraph`
  - Called by: nothing outside this file
  - Tests: none found
- `agtoosa/parser/project_records.py`: `spec_link_edges`, `resolve_refs`, `extract_run_journal`
  - Called by: `_spec_links` in `agtoosa/graph/project_graph.py`
  - Tests: none found

