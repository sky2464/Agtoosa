# DEV-213: Project constitution checked by every spec and plan

> **Cycle:** DEV-213  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#69](https://github.com/sky2464/Agtoosa/issues/69)

## 1. Goal Contract

- Outcome: a project writes principles once and every spec and plan is checked against them.
- Success proof: `agtoosa constitution check` exits 1 when a spec violates an error-level principle.

## 2. Acceptance Criteria

- **AC-1**: `docs/constitution.md` principles carry a level and an optional machine check (require-section, require, forbid, max-tasks).
- **AC-2**: Every spec and the Master-Plan are checked; a violation names the principle and the file.
- **AC-3**: An error-level violation refuses `spec approve`; a warn-level one does not.
- **AC-4**: `constitution amend` bumps the version and logs the change; principles without a check are listed as advisory.

## 3. Tasks

- [x] **Task 1.1**: Constitution parser and checks (`agtoosa/workflow/constitution.py`)
- [x] **Task 1.2**: `agtoosa constitution init|check|amend` and approval gate
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 5. Delivered

Docs: docs/spec-gates.md. Tests: tests/test_spec_gates.py.
