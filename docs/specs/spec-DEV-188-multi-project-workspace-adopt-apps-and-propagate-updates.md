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

## 3. Tasks

- [x] **Task 188.1**: Registry and adopt
- [x] **Task 188.2**: Status
- [x] **Task 188.3**: Propagate
- [x] **Task 188.4**: Tests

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
