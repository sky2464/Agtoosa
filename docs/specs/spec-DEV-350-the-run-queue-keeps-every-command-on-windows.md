# DEV-350: The run queue keeps every command on Windows

> **Cycle:** DEV-350  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story

---

## Interview

No interview was held: this repairs a defect that the Windows CI job found on 2026-12-30, so this spec has no `Interview: required` line.

### Found without asking

- A Windows run of `test_queue_is_safe_under_threads` kept 7 of 8 commands. `os.mkdir` on the lock folder raised `PermissionError` (WinError 5) because Windows was still removing the previous lock, and the run queue only waits for `FileExistsError`.
- Another run failed `test_independent_packages_run_side_by_side_and_both_land`: two packages replaced `.agtoosa/runs/active.json` at the same moment and Windows refused one of them with the same error.
- The graph refresh takes its lock with `os.link`, which Windows can refuse in the same way.

### Assumptions

- Chosen by Claude, not by Navid: on Windows a refused lock counts as taken, and the limits that already exist (4 seconds for the queue, the deadline for the refresh) end the wait when the folder is really closed to the user.

## 1. Goal Contract

- Outcome: On Windows, commands queued at the same moment are all kept and packages built side by side can both save their state, although Windows refuses a lock or file for an instant while another thread is done with it.
- Success proof: `python -m pytest tests/test_ops.py tests/test_auto_refresh.py -q` passes on Windows and Linux.

## 2. Acceptance Criteria

- **AC-1**: On Windows, queueing a command or refreshing the graph waits and tries again when the previous lock is still being removed.
- **AC-2**: On macOS and Linux, a lock folder that may not be created is still reported at once, and so is a state file that may not be replaced.
- **AC-3**: On Windows, saving the queue, the active runs, a run record or the live status tries again for up to 2 seconds when the file is refused, then reports the error.

## 3. Tasks

- [ ] **Task 1.1**: Do: treat a refused lock as taken on Windows. Change only: `agtoosa/workflow/run_queue.py`, `agtoosa/workflow/auto_refresh.py`, `tests/test_ops.py`, `tests/test_auto_refresh.py`. Leave alone: stale lock handling. Test: a refused lock is retried on Windows and raised elsewhere. Done when: `python -m pytest tests/test_ops.py tests/test_auto_refresh.py -q` passes on both. (AC-1, AC-2)
- [ ] **Task 1.2**: Do: replace shared state files through one helper that tries again on Windows. Change only: `agtoosa/core/local_process.py`, `agtoosa/workflow/run_queue.py`, `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/dispatch_recovery.py`, `agtoosa/workflow/live_status.py`, `tests/test_ops.py`. Leave alone: files that one process writes at a time. Test: a refused replace is tried again on Windows, reported at once elsewhere, and ends after the limit. Done when: `python -m pytest tests/test_ops.py tests/test_orchestration.py -q` passes on both. (AC-2, AC-3)

## 4. Dependencies

- DEV-325 (shipped): it added the Windows job.

## Approval

- 2026-12-30: approved by Claude (spec bc8f39392f3b), recorded by an agent
- 2026-12-30: approved by Claude (spec 23c3b2c41daa), recorded by an agent
