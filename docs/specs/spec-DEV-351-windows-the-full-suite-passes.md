# DEV-351: Windows: the full suite passes

> **Cycle:** DEV-351  
> **Status:** Build-ready
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Current baseline: [Windows job 163791310599](https://github.com/sky2464/Agtoosa/actions/runs/52905837747/job/163791310599) passed on main at `3212a7a` with 2,735 tests passed, 95 skipped and 21 subtests passed. The failures below are historical, not an outstanding failure count.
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
- **AC-4**: Studio accepts current writes and rejects stale revisions; prune preview never mutates files, a failed repair restores the original bytes, and the checksum check rejects altered release assets on Windows.
- **AC-5**: The windows-latest job is green with no test skipped only to get green.

## 3. Tasks

- [x] **Task 1.0**: Do: Open the dispatch guard explicitly as UTF-8 without changing lock semantics. Verify the existing test I/O conversion with a non-ASCII fixture under a non-UTF-8 default. Change only: `agtoosa/workflow/dispatch_recovery.py`, `tests/test_windows_portability.py`, `tests/test_dispatch_recovery.py`. Leave alone: Process ownership and recovery timing. Test: cite DEV-351 AC-2 in relevant regression tests. Done when: `python -m pytest tests/test_windows_portability.py tests/test_dispatch_recovery.py -q` passes. (AC-2)
- [x] **Task 1.1**: Do: Assert forward-slash relative IDs and links for nested paths with spaces in scanner, fleet, onboarding, intake and spec fixtures. Fix remaining mismatches at serialization only. Change only: `agtoosa/parser/scanner.py`, `agtoosa/parser/project_records.py`, `agtoosa/workflow/scan_fleet.py`, `agtoosa/workflow/onboard.py`, `agtoosa/workflow/intake.py`, `tests/test_parser.py`, `tests/test_scan_fleet.py`, `tests/test_onboard.py`, `tests/test_intake.py`, `tests/test_existing_project.py`. Leave alone: Native filesystem paths and workspace boundaries. Test: cite DEV-351 AC-1 in relevant regression tests. Done when: `python -m pytest tests/test_parser.py tests/test_scan_fleet.py tests/test_onboard.py tests/test_intake.py tests/test_existing_project.py -q` passes. (AC-1)
- [x] **Task 1.2**: Do: Exercise LF and CRLF inputs, compare recorded sizes and fingerprints with disk bytes, and check exact byte restoration after offboard and migration reversal. Fix only demonstrated differences. Change only: `agtoosa/workflow/auto_refresh.py`, `agtoosa/workflow/offboard.py`, `agtoosa/workflow/legacy_migrate.py`, `tests/test_auto_refresh.py`, `tests/test_offboard.py`, `tests/test_existing_project.py`. Leave alone: Unrelated files and existing user line endings. Test: cite DEV-351 AC-2 in relevant regression tests. Done when: `python -m pytest tests/test_auto_refresh.py tests/test_offboard.py tests/test_existing_project.py -q` passes. (AC-2)
- [x] **Task 1.3**: Do: Test missing FIFO support, denied symlink creation and unavailable shell hooks alongside supported cases. Guard by actual capability, not a blanket OS skip. Change only: `agtoosa/workflow/hook_guard.py`, `tests/test_scan_safety.py`, `tests/test_hook_guard.py`. Leave alone: Existing policy enforcement and supported POSIX cases. Test: cite DEV-351 AC-3 in relevant regression tests. Done when: `python -m pytest tests/test_scan_safety.py tests/test_hook_guard.py -q` passes. (AC-3)
- [x] **Task 1.4**: Do: Check valid Studio writes versus stale revisions, prune previews, rollback after a failing repair and verification of valid and altered release assets in temporary directories. Fix only reproduced regressions. Change only: `agtoosa/graph/server.py`, `agtoosa/refactor/prune.py`, `agtoosa/repair/agent.py`, `tests/test_studio_server.py`, `tests/test_prune.py`, `tests/test_repair_verification.py`, `tests/test_release_workflow.py`. Leave alone: Live workspaces, published releases and checksum requirements. Test: cite DEV-351 AC-4 in relevant regression tests. Done when: `python -m pytest tests/test_studio_server.py tests/test_prune.py tests/test_repair_verification.py tests/test_release_workflow.py -q` passes. (AC-4)
- [x] **Task 1.5**: Do: Audit the Windows workflow for full collection and a pinned install. Record the exact commit, CI URL, pass and skip counts, and justify each new skip. Require a green Windows run for the candidate revision, not only the baseline. Change only: `.github/workflows/pytest.yml`, `tests/test_bootstrap_windows.py`. Leave alone: Linux coverage, required checks and failure propagation. Test: cite DEV-351 AC-5 in relevant regression tests. Done when: `python -m pytest tests/test_bootstrap_windows.py -q` passes and the full Windows CI job succeeds. (AC-5)

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | UTF-8 guard | 1.0 | — | `agtoosa/workflow/dispatch_recovery.py`, `tests/test_windows_portability.py`, `tests/test_dispatch_recovery.py` | `python -m pytest tests/test_windows_portability.py tests/test_dispatch_recovery.py -q` | builder | standard |
| WP-2 | Portable paths | 1.1 | — | `agtoosa/parser/scanner.py`, `agtoosa/parser/project_records.py`, `agtoosa/workflow/scan_fleet.py`, `agtoosa/workflow/onboard.py`, `agtoosa/workflow/intake.py`, `tests/test_parser.py`, `tests/test_scan_fleet.py`, `tests/test_onboard.py`, `tests/test_intake.py`, `tests/test_existing_project.py` | `python -m pytest tests/test_parser.py tests/test_scan_fleet.py tests/test_onboard.py tests/test_intake.py tests/test_existing_project.py -q` | builder | standard |
| WP-3 | Byte fidelity | 1.2 | WP-2 | `agtoosa/workflow/auto_refresh.py`, `agtoosa/workflow/offboard.py`, `agtoosa/workflow/legacy_migrate.py`, `tests/test_auto_refresh.py`, `tests/test_offboard.py`, `tests/test_existing_project.py` | `python -m pytest tests/test_auto_refresh.py tests/test_offboard.py tests/test_existing_project.py -q` | builder | standard |
| WP-4 | Platform capabilities | 1.3 | WP-2 | `agtoosa/workflow/hook_guard.py`, `tests/test_scan_safety.py`, `tests/test_hook_guard.py` | `python -m pytest tests/test_scan_safety.py tests/test_hook_guard.py -q` | builder | standard |
| WP-5 | Restore and checksum | 1.4 | — | `agtoosa/graph/server.py`, `agtoosa/refactor/prune.py`, `agtoosa/repair/agent.py`, `tests/test_studio_server.py`, `tests/test_prune.py`, `tests/test_repair_verification.py`, `tests/test_release_workflow.py` | `python -m pytest tests/test_studio_server.py tests/test_prune.py tests/test_repair_verification.py tests/test_release_workflow.py -q` | builder | standard |
| WP-6 | Full-suite proof | 1.5 | WP-1, WP-2, WP-3, WP-4, WP-5 | `.github/workflows/pytest.yml`, `tests/test_bootstrap_windows.py` | `python -m pytest tests/test_bootstrap_windows.py -q` | builder | standard |

## 4. Dependencies

- DEV-325 shipped the Windows job and the first fixes. Keep the existing UTF-8 changes from commit `04fb63c`.
- The path and byte checks share the existing-project fixture. Run the final CI verification only after the focused checks.

## 5. Verify

- `python -m pytest -q -n auto --dist loadfile`
- `python -m agtoosa review --strict`
- Confirm the Windows job also runs the pinned release install. Record evidence without copying private paths or environment values.

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Installation fixtures | Spoofing and tampering | Pin release inputs; check known bytes and reject changed archives. |
| Test evidence | Repudiation and information disclosure | Record the commit, job URL and counts; keep private paths and environment values out of logs. |
| Hook and filesystem tests | Denial of service and elevation of privilege | Use temporary roots, bounded waits and inert fixtures; never request elevated privileges or run repository-supplied hooks. |

## Integration notes

- The guard in `agtoosa/workflow/dispatch_recovery.py` opens a text handle in append mode without an encoding. Preserve the lock lifetime used by dispatch acquisition and recovery.
- The CI baseline is not a substitute for criterion-specific proof. If a behavior already passes, add or extend the regression check rather than rewriting working code.

## Approval

- 2026-12-31: approved by Perplexity Computer (spec c926c016a705), recorded by an agent

## Evidence

- 2026-12-31 AC-5: [Full Windows suite and pinned install](https://github.com/sky2464/Agtoosa/actions/runs/53009298902/job/164134797711) passed for head `2b4ee1b9c8c7a82eb0c5abeae70bb5f16625457f` on merge revision `9c003f2dfc9ba1c1ef452bac1105cf09223e87a6`: 2,789 passed, 97 skipped, 24 subtests passed. [Base 97ae78f](https://github.com/sky2464/Agtoosa/actions/runs/53006726421/job/164126160009) had 2,767 passed, 97 skipped and 24 subtests passed. No new skips: the symlink and shell capability guards did not trigger; the existing POSIX layout skip remains. The archive test now checks the named ZIP against its original LF checksum without changing CRLF rejection.

- 2026-12-31 Task 1.0: `python -m pytest tests/test_windows_portability.py tests/test_dispatch_recovery.py -q` passed (exit 0)
- 2026-12-31 Task 1.1: `python -m pytest tests/test_parser.py tests/test_scan_fleet.py tests/test_onboard.py tests/test_intake.py tests/test_existing_project.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_auto_refresh.py tests/test_offboard.py tests/test_existing_project.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_scan_safety.py tests/test_hook_guard.py -q` passed (exit 0)
- 2026-12-31 Task 1.4: `python -m pytest tests/test_studio_server.py tests/test_prune.py tests/test_repair_verification.py tests/test_release_workflow.py -q` passed (exit 0)
- 2026-12-31 Task 1.5: `python -m pytest tests/test_bootstrap_windows.py -q` passed (exit 0)
