# DEV-218: Stale-evidence tracking — reevaluate when inputs change

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#74](https://github.com/sky2464/Agtoosa/issues/74)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa freshness record|stale|forget` marks recorded results stale when any input file changed or vanished.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A result is stale as soon as one input hash differs or the file is missing.
- **AC-2**: Recording again clears staleness.
- **AC-3**: Inputs outside the repository are refused.

## 3. Tasks

- [x] **Task 218.1**: Record input hashes
- [x] **Task 218.2**: Stale detection
- [x] **Task 218.3**: Tests

---

## 5. Delivered

Docs: docs/insight-tools.md. Tests: tests/test_insight.py.
