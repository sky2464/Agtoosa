# DEV-252: Agent memory and identity layers with curation

> **Cycle:** DEV-252  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#116](https://github.com/sky2464/Agtoosa/issues/116) — Epic #85 — cost-aware, resilient operations  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Role agents need identity that survives sessions, with different change rights: values only the owner edits, role editable by the lead, memory the agent writes itself. Memory also rots, so it needs curation.

**Source:** AtoBots Soul / Persona / Memory layers; DreamToosa memory curation (dedupe, conflicts, synthesis).

**Already in AgToosa (not to be duplicated):** Memory bank for architectural decisions exists in review; no agent identity layers; #39 has roles but no memory model.

---

## 2. Scope

- Three layers per role agent with change permissions enforced by DEV-243.
- Offline curation pass: dedupe, detect conflicts, synthesise, prune stale entries, always showing a diff for approval.
- Project memory files (AGENTS.md, CLAUDE.md, memory folder) lint for size and contradiction.

---

## 3. Acceptance Criteria

- **AC-1**: Conflicting memory entries are detected on a fixture.
- **AC-2**: Curation never applies without approval.
- **AC-3**: Layer permissions are covered by tests.

---

## 4. Dependencies

#39, DEV-243.

---

## 5. Delivered

Docs: docs/operations.md. Tests: tests/test_ops.py.
