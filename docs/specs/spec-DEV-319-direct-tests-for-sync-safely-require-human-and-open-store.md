# DEV-319: Direct tests for sync_safely, require_human and open_store

> **Cycle:** DEV-319  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- `sync_safely` (`agtoosa/workflow/plan_sync.py`) catches any sync error, warns on stderr, logs a `failed` entry and returns None; no test reaches it.
- `require_human` (`agtoosa/security/approvals.py`) raises `ApprovalError` unless `caller_identity()` is `human` (no agent env marker, stdin and stdout are TTYs); it guards approvals but has no direct test.
- `open_store` (`agtoosa/workflow/project_state.py`) returns None without `.agtoosa/graph.db`, else a `GraphStore`; no direct test.

### Asked and answered

- **Q1**: Scope: tests only, tests plus fixes for bugs they reveal, or `require_human` only? — **Answer:** 2 (tests plus fixes for any bug found).
- **Q2**: May a `require_human` fix loosen trust, or only tighten it? — **Answer:** "minimized test to absolute needed".

### Assumptions

- Tests are the minimum: one success and one failure test per function, in one new file `tests/test_untested_guards.py`.
- A fix to `require_human` may only refuse more callers, never fewer (environment can only lower trust).
- Any bug fix stays inside the three named functions; no caller changes.

## 1. Goal Contract

- Outcome: Each of sync_safely, require_human and open_store has a minimal direct test of its success and failure path, and any bug found is fixed
- Success proof: `python -m pytest tests/test_untested_guards.py -q` passes, and `agtoosa review` reports no cycles or layer violations.

## 2. Acceptance Criteria

- **AC-1**: `sync_safely` returns the sync result on success, and when `sync` raises it returns None, writes a warning to stderr and appends a `failed` log entry, without raising.
- **AC-2**: `require_human` raises `ApprovalError` when an agent env marker is set or stdin is not a TTY, and returns None for an interactive caller with no marker.
- **AC-3**: `open_store` returns None when `.agtoosa/graph.db` is absent and a `GraphStore` when it exists.
- **AC-4**: Any bug the tests reveal is fixed inside the named function, and a `require_human` fix never accepts a caller that was refused before.

## 3. Tasks

- [x] **Task 1.1**: Do: write minimal success and failure tests for the three functions using temp workspaces and monkeypatch. Change only: `tests/test_untested_guards.py`. Leave alone: all `agtoosa/` code. Test: `python -m pytest tests/test_untested_guards.py -q`. Done when: that command runs and every test either passes or exposes a real bug. (AC-1, AC-2, AC-3)
- [x] **Task 1.2**: Do: fix any bug exposed by Task 1.1, tighten-only for `require_human`; skip if none. Change only: `agtoosa/workflow/plan_sync.py`, `agtoosa/security/approvals.py`, `agtoosa/workflow/project_state.py`. Leave alone: callers and other modules. Test: `python -m pytest tests/test_untested_guards.py -q && agtoosa review`. Done when: both pass. (AC-4)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/plan_sync.py`: `sync_safely`, `_spec_paths`
  - Called by: `cmd_build_story` in `agtoosa/cli/build_cmd.py`, `cmd_dispatch` in `agtoosa/cli/build_cmd.py`, `cmd_tracker` in `agtoosa/cli/delivery_cmds.py` and 6 more
  - Tests: none found
- `agtoosa/security/approvals.py`: `require_human`, `_key_path`
  - Called by: `open_window` in `agtoosa/security/maintenance.py`, `close_window` in `agtoosa/security/maintenance.py`, `confirm` in `agtoosa/workflow/checkpoints.py` and 4 more
  - Tests: `killed_at` in `tests/test_dispatch_recovery.py`, `test_doctor_check_key` in `tests/test_verified_workflow_c.py`
- `agtoosa/workflow/project_state.py`: `open_store`
  - Called by: `cmd_first_screen` in `agtoosa/cli/help_cmd.py`, `cmd_status_plan` in `agtoosa/cli/platform_cmds.py`, `auto` in `agtoosa/workflow/dispatch.py` and 1 more
  - Tests: none found
- `agtoosa/cli/next_cmd.py`: `_open_store`
  - Called by: nothing outside this file
  - Tests: `test_small_cli_helpers` in `tests/test_verified_cli_c.py`
- `agtoosa/observability/causal.py`: `find_minimal_adjustment_set`, `_find_backdoor_paths`, `_is_path_blocked_by_z`
  - Called by: `cmd_telemetry` in `agtoosa/cli/observability_cmd.py`, `handle_tool_call` in `agtoosa/mcp/server.py`
  - Tests: `test_collider_conditioning_rejection` in `tests/test_causal.py`, `test_causal_engine_backdoor_and_adjustment` in `tests/test_verified_observability.py`

## Approval

- 2026-12-25: approved by Navid (spec 5d0d06fac152), recorded by an agent

## Evidence

- 2026-12-25 Task 1.1: `.venv/bin/python -m pytest tests/test_untested_guards.py -q` passed (exit 0)
- 2026-12-25 Task 1.2: `.venv/bin/python -m pytest tests/test_untested_guards.py -q` passed (exit 0)
