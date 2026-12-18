# DEV-205: AI plan copilot — risk, optimization and insight suggestions with accept/ignore

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#61](https://github.com/sky2464/Agtoosa/issues/61)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan advise [--accept id|--ignore id]` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Suggestions (risk, optimization, insight) are computed deterministically from the plan, each citing its basis.
- **AC-2**: Accept and ignore are recorded per suggestion id; ignored ones stay hidden.
- **AC-3**: The plan is never edited by the copilot.

## 3. Tasks

- [x] **Task 205.1**: Generate risk, optimization and insight suggestions
- [x] **Task 205.2**: Record accept and ignore decisions
- [x] **Task 205.3**: Tests including the never-edits guarantee

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
