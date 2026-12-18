# DEV-241: Plan health, readiness and local dashboard

> **Cycle:** DEV-241  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#105](https://github.com/sky2464/Agtoosa/issues/105) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Users want one answer to "how healthy is this plan": parsing, orphan detection, readiness, a health score.

**Source:** AgToosa-legacy [docs/AgToosa_Status.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Status.md), [docs/AgToosa_Dashboard.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Dashboard.md), [docs/AgToosa_StatusGuide.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_StatusGuide.md).

**Already in AgToosa (not to be duplicated):** `agtoosa status` shows graph health only. Studio shows architecture, not plan state.

---

## 2. Scope

- `agtoosa status plan|readiness|git` parses the Master-Plan, cross-references git, finds orphan specs and stories without specs.
- Health score with the factors shown; HTML dashboard export from local state.
- Honest metrics: unknown is shown as unknown.

---

## 3. Acceptance Criteria

- **AC-1**: Orphans and stale rows are listed with fix hints.
- **AC-2**: Dashboard renders offline from files only.
- **AC-3**: Score factors are individually testable.

---

## 4. Dependencies

DEV-226, #46.

---

## 5. Delivered

Docs: docs/plan-health.md. Tests: tests/test_platform_tools.py.
