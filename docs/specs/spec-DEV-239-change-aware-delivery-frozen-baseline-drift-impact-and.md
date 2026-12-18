# DEV-239: Change-aware delivery — frozen baseline, drift impact and adaptive rigor

> **Cycle:** DEV-239  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** low  
> **Tracker:** [sky2464/Agtoosa#103](https://github.com/sky2464/Agtoosa/issues/103) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Test depth should adapt to what changed: freeze an allowlist baseline, report drift impact, suggest more or less rigor before build, never block by default.

**Source:** AgToosa-legacy [docs/AgToosa_Change_Aware_Delivery.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Change_Aware_Delivery.md).

**Already in AgToosa (not to be duplicated):** Graph drift alarms and blast radius exist; no frozen baseline or rigor suggestion.

---

## 2. Scope

- `agtoosa baseline freeze` and `agtoosa drift assess` combine allowlist drift with blast radius into an impact report.
- Adaptive rigor suggestion (light, normal, deep) feeds `build` and #41.
- Provenance-aware context compile marks pack items that changed since baseline.

---

## 3. Acceptance Criteria

- **AC-1**: Drift report is deterministic and offline.
- **AC-2**: Suggestion never blocks unless the project opts in.
- **AC-3**: Fixture covers added, changed and removed files.

---

## 4. Dependencies

#41, DEV-255.

---

## 5. Delivered

Docs: docs/delivery.md. Tests: tests/test_delivery.py.
