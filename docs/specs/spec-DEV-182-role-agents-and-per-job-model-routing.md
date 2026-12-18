# DEV-182: Role agents and per-job model routing

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#39](https://github.com/sky2464/Agtoosa/issues/39)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-182.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-182.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa roles list|route JOB` maps jobs to roles and model tiers; model names come from .agtoosa/roles.json.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Six built-in roles route spec, build, review, qa, explore and ship jobs to a tier.
- **AC-2**: Unknown jobs fall back to the builder and say so.
- **AC-3**: Invalid role names or tiers are refused.

- **AC-4**: WHEN `/ag-plan` runs on a platform with agent files THE SYSTEM SHALL offer to install research, plan, build and check role agents (restored from legacy AC-001, Must)
- **AC-5**: THE SYSTEM SHALL read model routing from project config so it can be overridden without editing templates (restored from legacy AC-002, Must)
- **AC-6**: THE SYSTEM SHALL never route the main session to the smallest model tier (restored from legacy AC-003, Must)
- **AC-7**: WHEN the platform cannot route automatically THE SYSTEM SHALL suggest a model per job in plain text (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 182.1**: Role table and config
- [x] **Task 182.2**: Routing
- [x] **Task 182.3**: Command
- [x] **Task 182.4**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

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
