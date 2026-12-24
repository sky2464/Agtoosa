# DEV-294: Recover an interrupted dispatch

> **Cycle:** DEV-294
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-006](epic-006-safe-visible-agent-runs.md)

---

## Problem Statement

`build --dispatch` takes `.agtoosa/dispatch.lock`, a bare directory with no owner. A dispatch that is killed or loses power leaves it behind, and a person must delete it by hand. The same crash can leave agent processes still writing, a story worktree with half an integration in it, and no run record, because records are written only after a batch finishes.

---

## 1. Goal Contract

- Outcome: The next dispatch tells a dead run from a live one, cleans up after the dead one without losing work, and says what it did.
- Success proof: `tests/test_dispatch_recovery.py` kills a dispatch at each stage and shows the next one recovering, with no run lost from the record and no live run taken over.

## 2. Acceptance Criteria

- **AC-1**: The lock records the owning process, its start identity, the host and a heartbeat that the dispatcher refreshes while it runs.
- **AC-2**: A lock whose owner is gone is reclaimed automatically. A lock whose owner is alive, on another host, or unreadable is refused with a message naming the owner; nothing is changed.
- **AC-3**: Before reusing a lane, recovery stops any agent process group the dead run recorded, and refuses to continue if one cannot be confirmed stopped.
- **AC-4**: Each unit is recorded as started before its agent runs. Recovery closes every unfinished record as `interrupted`, saves the lane's diff with secrets redacted, and leaves a handoff note (DEV-296) and a decision card.
- **AC-5**: A story worktree left mid-integration by the dead run is saved as a patch and reset to its last commit. Changes that the dead run did not record as its own are never discarded; dispatch stops and names them.
- **AC-6**: `agtoosa build DEV-n --dispatch --recover` performs recovery alone and reports each recovered or refused item.

## 3. Tasks

- [x] **Task 1.1**: Lock ownership, heartbeat and stale detection in `agtoosa/workflow/dispatch.py`.
- [x] **Task 1.2**: Start-of-unit records, process-group tracking and the recovery routine.
- [x] **Task 1.3**: The `--recover` flag in `agtoosa/cli/build_cmd.py` and the docs in `docs/agent-runs.md`.
- [x] **Task 1.4**: Failure-path tests in `tests/test_dispatch_recovery.py`.

### Files

- `agtoosa/workflow/dispatch_recovery.py` (lock, process tracking and recovery, kept apart from the dispatcher)
- `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/agent_adapters.py`, `agtoosa/cli/build_cmd.py`, `agtoosa/cli/main.py`

## 4. Dependencies

DEV-281.

## 5. Notes

Resuming a half-finished unit from a checkpoint is out of scope: an interrupted unit runs again from the story branch.

## 6. Evidence

- 2026-12-23: `python -m pytest tests/test_dispatch_recovery.py tests/test_orchestration.py` passed. The dispatch is killed with SIGKILL after taking the lock, making a lane, recording the start, during the agent run and the checks, after the merge, after ticking, after the commit and after the record.
- The handoff note written here is the minimal one AC-4 needs; DEV-296 owns the full note.

## Approval

- 2026-12-23: approved by Navid (spec 45f8799f398e)
