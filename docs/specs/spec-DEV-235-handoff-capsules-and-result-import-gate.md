# DEV-235: Handoff capsules and result import gate

> **Cycle:** DEV-235  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#99](https://github.com/sky2464/Agtoosa/issues/99) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Work handed to another agent or machine needs scope, owned files, budget and verification commands, and what comes back must be reviewed against the acceptance criteria before a task closes.

**Source:** AgToosa-legacy [docs/AgToosa_Handoff.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Handoff.md), [docs/AgToosa_Guarded_Portable_Execution.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Guarded_Portable_Execution.md), [docs/AgToosa_Import.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Import.md).

**Already in AgToosa (not to be duplicated):** Context packs and `--output` export exist; no capsule format, return envelope or import review.

---

## 2. Scope

- `agtoosa handoff` exports a capsule for a story, wave or task: approved scope, file ownership, budgets, verify commands.
- Return envelope with evidence; `agtoosa import check|run` compares results to ACs, flags scope creep and out-of-scope edits.
- Capsules respect policy (DEV-237) and never contain secrets.

---

## 3. Acceptance Criteria

- **AC-1**: Round trip capsule to return to import passes on a fixture.
- **AC-2**: Out-of-scope edit in a return is flagged and blocks closure.
- **AC-3**: Secret scan runs on every capsule.

---

## 4. Dependencies

DEV-237, #47.

---

## 5. Delivered

Docs: docs/delivery.md. Tests: tests/test_delivery.py.
