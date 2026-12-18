# DEV-208: Security validation at every stage with a compliance report

> **Cycle:** DEV-208  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#64](https://github.com/sky2464/Agtoosa/issues/64)

## 1. Goal Contract

- Outcome: each stage (spec, build, review, ship) has a security check and one report says what passed, failed and was not checked.
- Success proof: `agtoosa compliance` writes a report where skipped stages are shown as skipped, never as passing.

## 2. Acceptance Criteria

- **AC-1**: spec checks approval validity; build checks structure rules and secrets in tracked files; review checks the policy and tracked state; ship checks dependency advisories.
- **AC-2**: A stage with no input is skipped, listed in the receipt, and the run is incomplete.
- **AC-3**: A line marked `agtoosa: allow-secret` and paths in `.agtoosa/secret-scan-ignore` are not flagged.
- **AC-4**: Output is markdown, json or sarif with the standard exit codes.

## 3. Tasks

- [x] **Task 1.1**: Stage runner and secret scan (`agtoosa/workflow/compliance.py`)
- [x] **Task 1.2**: `agtoosa compliance` command and report
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 5. Delivered

Docs: docs/hygiene.md. Tests: tests/test_hygiene.py.
