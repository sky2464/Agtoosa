# DEV-186: Isolated test home for dogfood copies

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#43](https://github.com/sky2464/Agtoosa/issues/43)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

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
