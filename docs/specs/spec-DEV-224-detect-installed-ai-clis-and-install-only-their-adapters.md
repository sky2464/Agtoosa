# DEV-224: Detect installed AI CLIs and install only their adapters

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#80](https://github.com/sky2464/Agtoosa/issues/80)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa adapters detect` and `adapters install --detected` use the CLIs found on PATH.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Only platforms whose CLI is on PATH are installed.
- **AC-2**: With none found the command says so and installs nothing.
- **AC-3**: Detection is injectable for tests.

## 3. Tasks

- [x] **Task 224.1**: Binary map
- [x] **Task 224.2**: Detect and install --detected
- [x] **Task 224.3**: Tests

---

## 5. Delivered

Docs: docs/setup-tools.md. Tests: tests/test_setup.py.
