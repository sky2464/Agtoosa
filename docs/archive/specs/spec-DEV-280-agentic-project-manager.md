# DEV-280: Agentic project manager

> **Cycle:** DEV-280
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

`agtoosa plan`, `next` and `ship` give schedules, estimates and status, but a person must run each step. The plan does not update itself from commits, PRs and CI, and nobody notices blocked or stale work unprompted.

---

## 1. Goal Contract

- Outcome: An agent keeps the plan true from repository events and reports what needs a human, while binding actions stay with people.
- Success proof: `tests/test_project_manager.py` shows the plan reconciling from git and PR events and a status digest that lists blockers, with no unapproved binding action taken.

## 2. Acceptance Criteria

- **AC-1**: A reconcile step reads git history, PR and CI state and updates plan item status, actuals and estimates, recording each change with its source event.
- **AC-2**: The manager detects blocked, stale, over-estimate and dependency-slip items and produces a daily or weekly digest through `agtoosa plan report` and the maintainer routine.
- **AC-3**: It proposes the next story (`agtoosa next`) and drafts specs, issues and PR descriptions; creating issues, merging, tagging and publishing need an explicit human decision card or flag.
- **AC-4**: Every automated action is logged to the evidence ledger, is undoable where file-based, and honors usage limits and circuit breakers (DEV-249, DEV-251).

## 3. Tasks

- [x] **Task 1.1**: Add `agtoosa/workflow/project_manager.py` reconcile and digest logic over plan and event data passed in.
- [x] **Task 1.2**: Wire the reconcile step into the maintainer routine (`agtoosa/cli/ops_cmds.py`), `agtoosa plan reconcile` and `plan report --digest` (`agtoosa/cli/plan_cmds.py`, `agtoosa/cli/main.py`) and the scheduled GitHub workflow `.github/workflows/agtoosa-project-manager.yml`.
- [x] **Task 1.3**: Add the approval-gated action list (`plan act`) and evidence-ledger records.
- [x] **Task 1.4**: Tests in `tests/test_project_manager.py`: event reconcile, blockers, gated actions, circuit breaker.

## 4. Dependencies

DEV-278, DEV-279. Pillar: Pillar 3: agentic automated project management.

## 5. Evidence

- `tests/test_project_manager.py` proves each criterion (comments name `DEV-280 AC-n`): reconcile from PR, commit and CI events, idempotence, undo, the digest, decision cards for gated actions, ledger records and the usage-limit, breaker and change-cap stops.
- Usage: [project-manager.md](../project-manager.md).

## Approval

- 2026-12-23: approved by Navid (spec 1aa16b682898)
