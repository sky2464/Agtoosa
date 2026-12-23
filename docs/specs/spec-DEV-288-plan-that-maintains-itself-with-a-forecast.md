# DEV-288: Plan that maintains itself, with a forecast

> **Cycle:** DEV-288  
> **Status:** Build-ready  
> **Type:** story  
> **Epic:** [EPIC-005](epic-005-one-connected-product.md)

---

## Problem Statement

Scheduling, critical path, capacity, reconcile and digest are built, but they read `docs/plan/plan.json`, which this repository does not have. There is no forecast, and `agtoosa next` orders by queue rank without consulting the schedule. The project-management part has working parts and no data.

---

## 1. Goal Contract

- Outcome: Schedule, status and forecast come from specs and from work that happened, with no plan file to keep by hand.
- Success proof: `tests/test_plan_sync.py` approves, builds and ships a fixture story with no manual plan command and finds the plan current; the forecast test gets equal dates from equal seeds.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa plan sync` creates or updates `docs/plan/plan.json` from the specs and the Master-Plan (title, status, dependencies), keeps every value a person set, and writes nothing on a second run with no changes.
- **AC-2**: `spec approve`, `build --done`, dispatch and `ship` run the same sync; a sync failure is reported and never blocks the command that triggered it.
- **AC-3**: Finishing a story records actual working days derived from its dated evidence and marks the value as derived; a value a person entered is never replaced.
- **AC-4**: `agtoosa plan forecast` reports 50 percent and 80 percent finish dates with the sample size, and the same seed returns the same dates.
- **AC-5**: With fewer than 5 finished stories that have both an estimate and an actual, the forecast reports insufficient history and shows only the existing schedule.
- **AC-6**: Within one Master-Plan wave, `agtoosa next` picks the ready story with the longest remaining dependent chain and prints that reason; the wave order set by the owner is never changed.
- **AC-7**: A dependency cycle is reported by story id, and `next` then uses queue order.

## 3. Tasks

- [x] **Task 1.1**: Add plan sync from specs and the Master-Plan, with preservation and no-op tests (AC-1).
- [x] **Task 1.2**: Derive actual working days from dated evidence lines (AC-3).
- [x] **Task 1.3**: Trigger sync from approve, build, dispatch and ship, and test the failure path (AC-2).
- [x] **Task 1.4**: Add the seeded forecast and the insufficient-history result (AC-4, AC-5).
- [x] **Task 1.5**: Order stories inside a wave by dependent chain, with the cycle fallback (AC-6, AC-7).
- [x] **Task 1.6**: Run sync on this repository and check in the generated plan (AC-1).

### Files

- `agtoosa/workflow/plan_sync.py` (new), `agtoosa/workflow/plan_forecast.py` (new), `agtoosa/workflow/planning.py`, `agtoosa/workflow/project_manager.py`, `agtoosa/workflow/next_router.py`
- `agtoosa/cli/plan_cmds.py`, `agtoosa/cli/spec_cmd.py`, `agtoosa/cli/build_cmd.py`, `agtoosa/cli/phase_cmds.py`, `agtoosa/cli/main.py`
- `tests/test_plan_sync.py` (new), `tests/test_plan_forecast.py` (new), `docs/plan/plan.json` (generated), `docs/plan.md`

### Design notes

- Specs and the Master-Plan stay the source of truth. `plan.json` is generated, and each field records whether a person or the sync set it.
- Sync fills the plan from documents; the existing `plan reconcile` then applies git, PR and CI events. They share one writer and one undo path.
- The forecast resamples past actual-to-estimate ratios over the remaining dependency graph with Python's `random.Random(seed)`. No new dependency.
- Logging: each sync logs its trigger, changed story ids and outcome, locally.

### Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Spec and plan text to plan file | Tampering: a malformed spec corrupts the plan | Validate before writing, write atomically and keep the last good file |
| Derived values | Repudiation: nobody can tell who set a value | Each field records its origin; changes go to the existing plan ledger |
| Forecast work | Denial of service: a very large plan makes simulation slow | Fixed upper limit on simulation rounds |
| Plan contents | Information disclosure: not applicable, only fields already in tracked documents are copied | Existing redaction applies |
| Caller identity | Spoofing: not applicable, local process with the user's rights | None needed |
| Sync rights | Elevation of privilege: sync marks a story approved | Sync reads the signed approval state and never writes it |

## 4. Dependencies

- None. It can be built in parallel with DEV-287.
- Builds on DEV-280 (delivered).

## Approval

- 2026-12-23: approved by Navid (spec 8bc4b5a9f02b)

## Evidence

- 2026-12-23 Task 1.1: `.venv/bin/python -m pytest -q tests/test_plan_sync.py tests/test_plan.py` passed (exit 0)
- 2026-12-23 Task 1.2: `.venv/bin/python -m pytest -q tests/test_plan_sync.py tests/test_plan.py tests/test_project_manager.py` passed (exit 0)
- 2026-12-23 Task 1.3: `.venv/bin/python -m pytest -q tests/test_plan_sync.py tests/test_spec_authoring.py tests/test_build_loop.py tests/test_phase_workflow.py tests/test_spec_cli.py tests/test_orchestration.py` passed (exit 0)
- 2026-12-23 Task 1.4: `.venv/bin/python -m pytest -q tests/test_plan_forecast.py tests/test_plan.py tests/test_plan_sync.py` passed (exit 0)
- 2026-12-23 Task 1.5: `.venv/bin/python -m pytest -q tests/test_plan_next.py tests/test_next_router.py tests/test_plan_sync.py tests/test_plan_forecast.py tests/test_verified_workflow_d.py` passed (exit 0)
- 2026-12-23 Task 1.6: `.venv/bin/python -m pytest -q tests/test_plan_sync.py tests/test_plan_forecast.py tests/test_plan_next.py tests/test_plan.py tests/test_next_router.py` passed (exit 0)
