# DEV-361: Refuse unsafe file names in a capsule result

> **Cycle:** DEV-361  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** quick

---

## Background

- Reproduced on `ffa3c98`: with owned files `src/api/**`, a result that lists `src/api/../../../etc/hosts` is accepted by `agtoosa capsule return`. `agtoosa import` uses the same check.
- The ownership patterns compare text, so `..` inside a name still matches a folder glob. The owned patterns are checked when a capsule is packed, but nothing checks the names in a result. The command records the name; it does not write to that path.
- Not in this story: criteria that change after the pack. That fix is on the branch `fix/DEV-355-remediation`, which does not change this check.
- Assumption: a name that is not the plain relative form is refused, not corrected.

## 1. Goal Contract

- Outcome: A returned result cannot pass the ownership check with a file name that leaves the owned folder.
- Success proof: `python -m pytest tests/test_capsule_paths.py tests/test_delivery.py -q` passes.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa capsule return` and `agtoosa import check|run` exit 1 with the problem `unsafe-path` when a changed file is absolute, has a `..`, `.` or empty part, holds a backslash, or starts with a drive letter. A file inside `.git/` or `.agtoosa/` is `out-of-scope` even when the capsule owns `**`. Nothing is recorded.
- **AC-2**: A plain relative name inside the owned files is accepted as before, also when it contains dots, spaces or non-ASCII letters.

## 3. Tasks

- [x] **Task 1**: Do: refuse unsafe names in `check`, before the ownership comparison. Change only: `agtoosa/workflow/handoff.py`, `docs/delivery.md`, `docs/product-truth.json`, `tests/test_capsule_paths.py`. Leave alone: the capsule format, the schemas and the spec comparison of DEV-355. Test: each unsafe form through both commands, and valid names. Done when: `python -m pytest tests/test_capsule_paths.py tests/test_delivery.py -q` passes. (AC-1, AC-2)

## 4. Dependencies

- DEV-336 (capsule commands).

## Approval

- 2026-12-30: approved by Navid (spec b54d6d240074), recorded by an agent

## Evidence

- 2026-12-30 Task 1: `/Users/chicademy/Documents/Code/Agtoosa-DEV-361/../Agtoosa/.venv/bin/python -m pytest tests/test_capsule_paths.py tests/test_delivery.py -q` passed (exit 0)
