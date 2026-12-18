# DEV-184: Right-Sized Testing — Tests Only When Needed or Asked

> **Cycle:** DEV-184  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#41](https://github.com/sky2464/Agtoosa/issues/41)

## 1. Goal Contract

- Outcome: a change only triggers tests when it needs them or someone asks, and the relevant tests are named.
- Success proof: `agtoosa test scope` says required, not needed, skipped or unknown with a reason.

## 2. Acceptance Criteria

- **AC-1**: Docs-only and config-only changes report "not needed".
- **AC-2**: A source change is "required" and lists the tests named for the module, falling back to tests that import it.
- **AC-3**: `--ask` always requires tests; `--skip` is explicit and reported.
- **AC-4**: When what changed cannot be determined the verdict is "unknown", never "not needed".

- **AC-5**: WHEN `/ag-build tdd` plans tests THE SYSTEM SHALL size them to the change and every Must AC (restored from legacy AC-001, Must)
- **AC-6**: WHILE a slice is in progress THE SYSTEM SHALL run the affected test file first and the full suite once before review (restored from legacy AC-002, Must)
- **AC-7**: WHEN `/ag-build` finds missing tests for non-Must behaviour the user didn't ask to test THE SYSTEM SHALL note it without blocking (restored from legacy AC-003, Must)
- **AC-8**: THE SYSTEM SHALL record full-suite runs per story before and after in evidence (restored from legacy AC-004, Must)
- **AC-9**: THE SYSTEM SHALL require the first slice to be a real end-to-end tested path (restored from legacy AC-005, Should)

## 3. Tasks

- [x] **Task 1.1**: Classifier and decision (`agtoosa/workflow/testing_scope.py`)
- [x] **Task 1.2**: `agtoosa test scope` — _Requirements: AC-5, AC-6, AC-7, AC-8, AC-9_

> **Note:** Legacy source spec: [docs/archived/spec-DEV-184.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-184.md).

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/framework-safety.md. Tests: tests/test_framework_safety.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-5 (Must) |
| AC-002 | restored | Restored as AC-6 (Must) |
| AC-003 | restored | Restored as AC-7 (Must) |
| AC-004 | restored | Restored as AC-8 (Must) |
| AC-005 | restored | Restored as AC-9 (Should) |
