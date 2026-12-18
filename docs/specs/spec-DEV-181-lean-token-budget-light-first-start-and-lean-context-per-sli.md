# DEV-181: Lean token budget — light first start and lean context per slice

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#38](https://github.com/sky2464/Agtoosa/issues/38)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-181.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-181.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa budget first-start|slice DEV-n` builds context within a configurable token budget.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The first start carries only the charter heading and fits the budget.
- **AC-2**: A slice carries the criteria, open tasks and only the files it names.
- **AC-3**: What was left out is listed; paths outside the repository are never read.

- **AC-4**: THE SYSTEM SHALL provide a reproducible measurement of first-start and per-slice tokens and record baseline and after values in evidence (restored from legacy AC-001, Must)
- **AC-5**: WHEN a session starts THE SYSTEM SHALL load only the entry file and Project Intake Protocol, deferring sub-workflow docs until invoked (restored from legacy AC-002, Must)
- **AC-6**: THE SYSTEM SHALL reduce first-start tokens by at least 25% from the recorded baseline (restored from legacy AC-003, Must)
- **AC-7**: WHEN `/ag-build` starts a slice THE SYSTEM SHALL use a compact per-slice brief instead of whole docs (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 181.1**: Estimate tokens
- [x] **Task 181.2**: First-start and slice builders
- [x] **Task 181.3**: Command and budget config
- [x] **Task 181.4**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/workflow-tools.md. Tests: tests/test_flow.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
| AC-004 | restored | Restored as AC-7 (Should) |
