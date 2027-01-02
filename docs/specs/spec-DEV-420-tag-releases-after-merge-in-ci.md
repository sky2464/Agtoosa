# DEV-420: Tag releases after merge in CI

> **Cycle:** DEV-420  
> **Status:** Build-ready  
> **Target version:** 0.1.9  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Nothing recorded yet.

### Asked and answered

- Nothing recorded yet.

### Assumptions

- **Assumptions accepted by the person:** "Approve DEV-419 through DEV-422 (created as DEV-403..406 on a stale branch) and move them to next release" (Navid, 2027-01-01), after reviewing the root-cause brainstorm for slow ag-ship.

## 1. Goal Contract

- Outcome: A workflow on main tags and releases when the version changes
- Success proof: workflow test detects version bump and tags once

## 2. Acceptance Criteria

- **AC-1**: Push to main with a new version creates the tag and release
- **AC-2**: Push without a version change creates no tag
- **AC-3**: An existing tag is never recreated

## 3. Tasks

- [x] **Task 1.1**: Add post-merge release workflow Change only: `.github/workflows/release-on-merge.yml`, `.github/workflows/release-binaries.yml`, `scripts/release_on_merge.py`, `docs/releasing.md`, `tests/test_release_on_merge.py`. Criteria: AC-1, AC-2, AC-3.

## 4. Dependencies

- None recorded.

## Approval

- 2027-01-01: approved by Navid (spec abe930cde01c), recorded by an agent
- 2027-01-02: approved by Navid (spec a174a908539d), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_release_on_merge.py tests/test_release_workflow.py` passed (exit 0)

## Amendments

- 2027-01-02: Name the files each task changed and the criteria it proves (after approval; needs re-approval)
