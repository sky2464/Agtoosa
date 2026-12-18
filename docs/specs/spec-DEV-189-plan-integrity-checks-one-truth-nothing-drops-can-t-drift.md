# DEV-189: Plan integrity checks: one truth, nothing drops, can't drift

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#46](https://github.com/sky2464/Agtoosa/issues/46)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-189.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-189.md).

---

## 1. Goal Contract

- **Outcome:** Plan health covers one truth and drift; `agtoosa integrity --since <ref>` adds the nothing-drops check.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A story that vanished from the Master-Plan without a Done spec is reported.
- **AC-2**: Done stories are not reported.
- **AC-3**: Refs are validated.

- **AC-4**: WHEN a Done or Shipped row disappears from Master-Plan without an archive entry THE SYSTEM SHALL fail the check (restored from legacy AC-001, Must)
- **AC-5**: THE SYSTEM SHALL flag the drift patterns from #140 and #166 via fixtures (restored from legacy AC-002, Must)
- **AC-6**: THE SYSTEM SHALL require a single findings/parking-lot section (restored from legacy AC-003, Should)
- **AC-7**: WHEN a story is marked ready THE SYSTEM SHALL verify the ready-for-build checklist (restored from legacy AC-004, Should)

## 3. Tasks

- [x] **Task 189.1**: Compare Master-Plan ids across a ref
- [x] **Task 189.2**: Command
- [x] **Task 189.3**: Tests — _Requirements: AC-4, AC-5, AC-6, AC-7_

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Should) |
| AC-004 | restored | Restored as AC-7 (Should) |
