# DEV-240: Cross-framework interchange with Spec Kit, OpenSpec, BMAD and Kiro formats

> **Cycle:** DEV-240  
> **Wave:** 4 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** low  
> **Tracker:** [sky2464/Agtoosa#104](https://github.com/sky2464/Agtoosa/issues/104) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Specs should move between ecosystems with an explicit loss report instead of silent data loss.

**Source:** AgToosa-legacy [docs/AgToosa_Cross_Framework_Interchange.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Cross_Framework_Interchange.md); SecToosa Kiro integration.

**Already in AgToosa (not to be duplicated):** None. #68 covers only a Kiro platform adapter.

---

## 2. Scope

- `agtoosa interchange export|import <framework>` with a normalized manifest and a loss report.
- Fixture-based providers for Spec Kit, OpenSpec, BMAD and Kiro.
- Derived artifacts never replace the Master-Plan.

---

## 3. Acceptance Criteria

- **AC-1**: Round trip on fixtures reports exactly what was lost.
- **AC-2**: Import is proposal-only.
- **AC-3**: Kiro steering files supported (coordinate with #68).

---

## 4. Dependencies

#68, DEV-227.

---

## 5. Delivered

Docs: docs/delivery.md. Tests: tests/test_delivery.py.
