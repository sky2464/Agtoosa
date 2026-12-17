# DEV-180: Calm conversational start — say hi, pick a project, then work

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#37](https://github.com/sky2464/Agtoosa/issues/37)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** `agtoosa hello [--pick NAME]` greets, offers known projects and gives at most two next steps without scanning or building anything.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: The start is light: no graph build and no file scan.
- **AC-2**: At most two next steps and at most one question.
- **AC-3**: An unknown project name lists the known ones and asks which to work on.

## 3. Tasks

- [x] **Task 180.1**: Project registry
- [x] **Task 180.2**: Greeting by experience level
- [x] **Task 180.3**: Command
- [x] **Task 180.4**: Tests

---

## 5. Delivered

Docs: docs/workflow-tools.md. Tests: tests/test_flow.py.
