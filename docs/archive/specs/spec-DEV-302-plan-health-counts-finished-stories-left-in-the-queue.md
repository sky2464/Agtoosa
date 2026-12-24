# DEV-302: Plan health counts finished stories left in the queue

> **Cycle:** DEV-302  
> **Status:** ✅ Shipped  
> **Type:** story

---

## 1. Goal Contract

- Outcome: `agtoosa status plan` reports finished stories left in a queue table and never shows 100 while a factor fails.
- Success proof: `tests/test_platform_tools.py` passes, and `agtoosa status plan` on this repository lists the finished stories still queued.
- Non-goals: releasing or moving those stories; changing approvals, evidence or `agtoosa ship`.

## 2. Acceptance Criteria

- **AC-1**: A row in a table with `Story` and `Spec` columns and no `Status`, `State`, `Shipped`, `Delivered` or `Done` column, whose spec status is finished, is reported as `still queued`; an open or missing spec is not.
- **AC-2**: A spec marked "Delivered" and a plan status cell reading "Delivered" are reported as agreeing.
- **AC-3**: A queued row never takes a status from its title or other cells.
- **AC-4**: The score is at most 99 while any known factor is below 100%.
- **AC-5**: The report for a queued row shows a fix that names `agtoosa ship DEV-n --readiness` before release.

## 3. Tasks

- [x] **Task 1.1**: Flag queue rows and report finished ones in `agtoosa/workflow/plan_health.py`, tested in `tests/test_platform_tools.py` (AC-1, AC-2, AC-3, AC-5).
- [x] **Task 1.2**: Cap the score in `agtoosa/workflow/plan_health.py`, tested in `tests/test_platform_tools.py` (AC-4).
- [x] **Task 1.3**: Describe the queue rule and the score cap in `docs/plan-health.md` (AC-1, AC-4).

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-23: approved by Navid (spec 789686ad7a48)
- 2026-12-23: approved by Navid (spec 29a6e724c7ce)

## Evidence

- 2026-12-23 Task 1.1: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m pytest tests/test_platform_tools.py -q` passed (exit 0)
- 2026-12-23 Task 1.2: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m pytest tests/test_platform_tools.py -q` passed (exit 0)
- 2026-12-23 Task 1.3: `/Users/chicademy/Documents/Code/Agtoosa/.venv/bin/python -m pytest tests/test_platform_tools.py -q` passed (exit 0)

## Amendments

- 2026-12-23: renumbered from DEV-293, which the ag-ship spec already used.
