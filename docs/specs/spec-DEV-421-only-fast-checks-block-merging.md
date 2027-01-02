# DEV-421: Only fast checks block merging

> **Cycle:** DEV-421  
> **Status:** Build-ready  
> **Target version:** 0.1.9  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Nothing recorded yet.

### Asked and answered

- Nothing recorded yet.

### Assumptions

- **Assumptions accepted by the person:** "Approve DEV-419 through DEV-422 (created as DEV-403..406 on a stale branch) and move them to next release" (Navid, 2027-01-01), after reviewing the root-cause brainstorm for slow ag-ship.

## 1. Goal Contract

- Outcome: Windows shards and the benchmark run after merge or stay non-blocking; Linux pytest, lint and architecture gate remain required
- Success proof: workflow config test asserts required check set

## 2. Acceptance Criteria

- **AC-1**: Windows shards and benchmark do not block auto-merge
- **AC-2**: Windows shards and benchmark still run on main after merge
- **AC-3**: Linux pytest, lint and architecture gate remain required

## 3. Tasks

- [x] **Task 1.1**: Split blocking and post-merge CI jobs Change only: `scripts/ci_scope.py`, `.github/workflows/agtoosa-benchmark.yml`, `tests/test_ci_scope.py`. Criteria: AC-1, AC-2, AC-3.

## 4. Dependencies

- None recorded.

## Approval

- 2027-01-01: approved by Navid (spec 78facd6009d4), recorded by an agent
- 2027-01-02: approved by Navid (spec 785eb684dd9c), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_ci_scope.py` passed (exit 0)

## Amendments

- 2027-01-02: Name the files each task changed and the criteria it proves (after approval; needs re-approval)
