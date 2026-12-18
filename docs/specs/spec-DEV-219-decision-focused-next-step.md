# DEV-219: Decision-focused next step

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#75](https://github.com/sky2464/Agtoosa/issues/75)  
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa decide` states the one decision that unblocks the next step, with at most two options and a recommendation.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: An open question in a spec comes first and offers answer-now or assume.
- **AC-2**: Otherwise the routed phase is offered with the option to pick another story.
- **AC-3**: Never more than two options.

## 3. Tasks

- [x] **Task 219.1**: Build the decision from spec questions and the router
- [x] **Task 219.2**: Command
- [x] **Task 219.3**: Tests

---

## 5. Delivered

Docs: docs/insight-tools.md. Tests: tests/test_insight.py.
