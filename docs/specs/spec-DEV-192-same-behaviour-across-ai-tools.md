# DEV-192: Same behaviour across AI tools

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#49](https://github.com/sky2464/Agtoosa/issues/49)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-192.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-192.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa parity` compares the managed rules block in every installed adapter file.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A drifted adapter file is reported with the fix.
- **AC-2**: Files without a managed block are reported.
- **AC-3**: Consistent installs exit 0.

- **AC-4**: THE SYSTEM SHALL publish a parity table of welcome, guard and routing per platform (restored from legacy AC-001, Must)
- **AC-5**: THE SYSTEM SHALL back every 'supported' cell with a bats or pester test (restored from legacy AC-002, Must)
- **AC-6**: WHEN a platform cannot support a feature THE SYSTEM SHALL document the fallback in that platform's entry file (restored from legacy AC-003, Should)

## 3. Tasks

- [x] **Task 192.1**: Hash the managed block per adapter
- [x] **Task 192.2**: Command
- [x] **Task 192.3**: Tests — _Requirements: AC-4, AC-5, AC-6_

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
