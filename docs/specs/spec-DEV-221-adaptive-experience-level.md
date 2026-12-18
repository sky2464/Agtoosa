# DEV-221: Adaptive experience level

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#77](https://github.com/sky2464/Agtoosa/issues/77)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa level show|set` keeps a local experience level that follows usage unless fixed by the person.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Level is suggested from local command counts and never leaves the machine.
- **AC-2**: An explicit choice is never overridden until set back to auto.
- **AC-3**: Replies keep the same facts at every level and at most two next steps.

## 3. Tasks

- [x] **Task 221.1**: Usage counts and thresholds
- [x] **Task 221.2**: Shaping helper
- [x] **Task 221.3**: Command
- [x] **Task 221.4**: Tests

---

## 5. Delivered

Docs: docs/insight-tools.md. Tests: tests/test_insight.py.
