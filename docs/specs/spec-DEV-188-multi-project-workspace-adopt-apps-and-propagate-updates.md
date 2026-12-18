# DEV-188: Multi-project workspace — adopt apps and propagate updates

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#45](https://github.com/sky2464/Agtoosa/issues/45)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-188.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-188.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa workspace adopt|list|status|propagate` manages several repositories from one registry.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Only git repositories can be adopted.
- **AC-2**: Propagate is a dry run unless --apply and refreshes only adapter files that already exist.
- **AC-3**: Projects without adapter files are skipped, never created.

- **AC-4**: THE SYSTEM SHALL keep a local registry of projects with add, list and remove commands (restored from legacy AC-001, Must)
- **AC-5**: WHEN an existing repo is adopted THE SYSTEM SHALL write the platform instruction files through the normal install path (restored from legacy AC-002, Must)
- **AC-6**: WHEN AgToosa updates THE SYSTEM SHALL offer per-app updates for every registered app (restored from legacy AC-003, Must)
- **AC-7**: WHEN an app session closes THE SYSTEM SHALL write a lean close-out log entry (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 188.1**: Registry and adopt
- [x] **Task 188.2**: Status
- [x] **Task 188.3**: Propagate
- [x] **Task 188.4**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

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
