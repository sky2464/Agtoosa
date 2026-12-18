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

## 3. Tasks

- [x] **Task 186.1**: Build the isolated environment
- [x] **Task 186.2**: Add the command
- [x] **Task 186.3**: Tests

---

## 5. Delivered

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Should) |
