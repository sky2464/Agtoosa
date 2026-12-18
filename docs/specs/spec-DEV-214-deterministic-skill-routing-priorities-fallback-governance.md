# DEV-214: Deterministic skill routing with priorities, fallback and catalog governance

> **Cycle:** DEV-214  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#70](https://github.com/sky2464/Agtoosa/issues/70)

## 1. Goal Contract

- Outcome: a request routes to the same skill every time, and the catalog's priorities, fallbacks and deprecations are validated.
- Success proof: `agtoosa skill route "<text>"` explains every candidate, and `agtoosa skill check` exits 1 on a broken catalog.

## 2. Acceptance Criteria

- **AC-1**: Routing is a pure function of the text and the catalog; the winner is decided by priority, then distinct triggers, then longest trigger, then name.
- **AC-2**: With no match the fallback skill is used and the result says it was a fallback.
- **AC-3**: A deprecated skill redirects to its replacement, or falls back when it has none.
- **AC-4**: `skill check` reports missing fallbacks, fallback cycles, deprecated skills without replacement and equal-priority trigger overlaps.
- **AC-5**: Projects add or change routes in `.agtoosa/skills.yml`; unknown keys are rejected.

## 3. Tasks

- [x] **Task 1.1**: Router and catalog governance (`agtoosa/workflow/skill_router.py`)
- [x] **Task 1.2**: `agtoosa skill route|check`
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 5. Delivered

Docs: docs/spec-gates.md. Tests: tests/test_skill_router.py.
