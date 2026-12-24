# DEV-281: Agent run orchestration from specs

> **Cycle:** DEV-281
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

Work packages and lanes describe parallel work, but dispatching a story to coding agents, checking the result and retrying is manual. Runs are not linked back to the spec and plan.

---

## 1. Goal Contract

- Outcome: An approved spec can be dispatched as bounded agent runs that report evidence back to the story.
- Success proof: `agtoosa build DEV-n --dispatch` runs work packages in isolated worktrees in `tests/test_orchestration.py` and records evidence per task.

## 2. Acceptance Criteria

- **AC-1**: Work packages with no unmet dependency are dispatched to configured agent adapters, each in its own git worktree with a token and time budget.
- **AC-2**: Each run receives a compiled context packet (DEV-282) and the spec's acceptance criteria, and returns a diff, test results and a run record linked to the task.
- **AC-3**: A task is ticked only when its tests and the architecture gate pass; failures retry within the budget, then stop and ask a human.
- **AC-4**: Runs never push, merge or touch protected framework files; results land on a branch for the one-PR-per-story flow.

## 3. Tasks

- [x] **Task 1.1**: Add the dispatcher over `lane` and `build_loop` with worktree isolation and budgets (`agtoosa/workflow/dispatch.py`, `agtoosa/workflow/build_loop.py`, `agtoosa/workflow/spec_model.py`, `agtoosa/cli/build_cmd.py`, `agtoosa/cli/main.py`).
- [x] **Task 1.2**: Add adapter contracts and a fake adapter for tests (`agtoosa/workflow/agent_adapters.py`).
- [x] **Task 1.3**: Record run nodes in the graph (DEV-278) and surface them in live status (`agtoosa/parser/project_records.py`, `agtoosa/workflow/live_status.py`, `agtoosa/cli/ops_cmds.py`).
- [x] **Task 1.4**: Tests in `tests/test_orchestration.py`: dependency order, budget stop, failed gate, protected paths.

## 4. Dependencies

DEV-278, DEV-280, DEV-282. Pillar: Pillar 3: agentic automated project management.

## 5. Evidence

- 2026-12-23: `python -m pytest tests/test_orchestration.py` covers AC-1 to AC-4. Usage and the limits of the guards: `docs/agent-runs.md`.
- The guards detect and refuse what a run changed; they are not an operating-system sandbox.

## Approval

- 2026-12-23: approved by Navid (spec 0d2cc40f4520)
