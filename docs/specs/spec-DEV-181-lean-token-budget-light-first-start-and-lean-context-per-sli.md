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

## 3. Tasks

- [x] **Task 181.1**: Estimate tokens
- [x] **Task 181.2**: First-start and slice builders
- [x] **Task 181.3**: Command and budget config
- [x] **Task 181.4**: Tests

---

## 5. Delivered

Docs: docs/workflow-tools.md. Tests: tests/test_flow.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
| AC-004 | restored | Restored as AC-7 (Should) |
