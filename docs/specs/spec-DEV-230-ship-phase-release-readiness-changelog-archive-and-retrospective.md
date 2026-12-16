# DEV-230: Ship phase — release readiness, changelog, archive and retrospective

> **Cycle:** DEV-230  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#94](https://github.com/sky2464/Agtoosa/issues/94) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Shipping is more than proof: readiness gates, changelog, archiving finished specs, and a retrospective that records Keep/Stop/Start and proposes (never applies) follow-ups.

**Source:** AgToosa-legacy `/agtoosa-ship`, Retro and Readiness docs.

**Already in AgToosa (not to be duplicated):** `agtoosa ship [story]` verifies the proof graph and the release gate.

---

## 2. Scope

- Part 0 readiness (critical failures block); Part 1 changelog entry, archive of the finished spec, Master-Plan update.
- `ship retro` writes a dated retrospective with evidence links and proposes bounded follow-up tasks for approval.
- Deploy hook is explicit and consented; nothing deploys implicitly.

---

## 3. Acceptance Criteria

- **AC-1**: Ship of a verified story updates changelog, archive and plan in one run.
- **AC-2**: Retro proposals are written as pending tasks, not applied.
- **AC-3**: Critical readiness failure blocks and says why.

---

## 4. Dependencies

DEV-225, DEV-232.

---

## 5. Delivered

Docs: docs/workflow-commands.md. Tests: tests/test_phase_workflow.py.
