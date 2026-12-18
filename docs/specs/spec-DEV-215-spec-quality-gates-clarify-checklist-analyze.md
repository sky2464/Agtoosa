# DEV-215: Spec quality gates — clarify, requirements checklist and cross-artifact analysis

> **Cycle:** DEV-215  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#71](https://github.com/sky2464/Agtoosa/issues/71)

## 1. Goal Contract

- Outcome: ambiguity, missing requirements and cross-file inconsistencies are found before a spec is approved.
- Success proof: `agtoosa spec clarify|checklist|analyze DEV-n` exits 1 on any must-fix item and `spec approve` is refused for the same items.

## 2. Acceptance Criteria

- **AC-1**: clarify flags open `[NEEDS CLARIFICATION]` markers (must-fix) and vague or unobservable criteria (should-fix).
- **AC-2**: checklist reports pass or fail for goal contract, criteria, tasks and placeholders.
- **AC-3**: analyze finds duplicate criteria, task references to missing criteria, Done specs with open tasks, and plan/spec mismatches.
- **AC-4**: must-fix items refuse approval.

## 3. Tasks

- [x] **Task 1.1**: Quality checks (`agtoosa/workflow/spec_quality.py`)
- [x] **Task 1.2**: `spec clarify|checklist|analyze` and approval gate
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 5. Delivered

Docs: docs/spec-gates.md. Tests: tests/test_spec_gates.py.
