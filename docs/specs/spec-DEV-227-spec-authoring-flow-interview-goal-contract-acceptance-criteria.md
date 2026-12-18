# DEV-227: Spec authoring flow — interview, goal contract, acceptance criteria, work packages and approval gate

> **Cycle:** DEV-227  
> **Wave:** 1 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#91](https://github.com/sky2464/Agtoosa/issues/91) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

The Python repo consumes specs but cannot author them. The legacy flow turns an idea into a spec with goal contract, numbered acceptance criteria, a wave plan and a work-package DAG, and gates approval.

**Source:** AgToosa-legacy [docs/AgToosa_Spec.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Spec.md), [docs/SPEC-FORMAT.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/SPEC-FORMAT.md); [agent-skills](https://github.com/addyosmani/agent-skills/tree/1f66d57a5e1b041b11e49a8cdca275aa472f0131) spec-driven-development at commit `1f66d57`.

**Already in AgToosa (not to be duplicated):** Spec files under `docs/specs/` are parsed into story nodes; no authoring, amend or approve commands.

---

## 2. Scope

- `agtoosa spec new|amend|approve|quick`: interview, draft `docs/specs/spec-DEV-nnn-*.md` in the repo's format, assign the next DEV id, add the Master-Plan row.
- Spec has Goal Contract, AC-nnn list, wave plan, optional work-package DAG (ids, owners, merge order).
- Approval appends an approved marker and moves the story to build-ready; amend after approval is logged.
- `quick` path for small chores without a full spec.

---

## 3. Acceptance Criteria

- **AC-1**: A new spec parses back into story and criterion nodes in the graph.
- **AC-2**: Approval is refused while quality checks (#71) report must-fix gaps.
- **AC-3**: Amend history is recorded.
- **AC-4**: IDs never collide with existing DEV ids.

---

## 4. Dependencies

DEV-225, #71 spec quality gates, #69 constitution.

## 5. Delivered

Docs: docs/simple-flow.md. Tests: tests/test_spec_authoring.py.
