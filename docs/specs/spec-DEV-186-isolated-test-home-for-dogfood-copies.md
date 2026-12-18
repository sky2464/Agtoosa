# DEV-186: Isolated test home for dogfood copies

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#43](https://github.com/sky2464/Agtoosa/issues/43)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-186.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-186.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa sandbox -- <cmd>` runs a command with a throwaway home and no credentials.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The real home directory is never read or written by the sandboxed command.
- **AC-2**: Credential-looking environment variables are removed.
- **AC-3**: The temporary home is deleted afterwards.

- **AC-4**: WHEN `AGTOOSA_HOME` test mode is set THE SYSTEM SHALL read and write config only under that home (restored from legacy AC-001, Must)
- **AC-5**: THE SYSTEM SHALL provide a sync command that refreshes the test copy from main (restored from legacy AC-002, Must)
- **AC-6**: THE SYSTEM SHALL show a visible marker when running from a test home (restored from legacy AC-003, Should)

## 3. Tasks

- [x] **Task 186.1**: Build the isolated environment
- [x] **Task 186.2**: Add the command
- [x] **Task 186.3**: Tests — _Requirements: AC-4, AC-5, AC-6_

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
