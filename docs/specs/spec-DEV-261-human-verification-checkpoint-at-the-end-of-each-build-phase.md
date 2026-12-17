# DEV-261: Human verification checkpoint at the end of each build phase

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#143](https://github.com/sky2464/Agtoosa/issues/143)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** `agtoosa checkpoint status|confirm DEV-n [PHASE]` lets a spec stop a phase for a manual check.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A story with an unconfirmed or invalidated checkpoint cannot ship (ship readiness reports it as critical).
- **AC-2**: The record names the verifier and the commit, and only a person can confirm.
- **AC-3**: Ticking tasks does not invalidate a confirmation, but changing the phase does; stories without checkpoints behave as before.

## 3. Tasks

- [x] **Task 261.1**: Parse phases and checkpoints
- [x] **Task 261.2**: Confirm and invalidate
- [x] **Task 261.3**: Ship readiness check
- [x] **Task 261.4**: Protect records from agent edits
- [x] **Task 261.5**: Tests

---

## 5. Delivered

Docs: docs/workflow-tools.md. Tests: tests/test_flow.py.
