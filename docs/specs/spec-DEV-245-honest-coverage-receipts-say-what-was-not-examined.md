# DEV-245: Honest coverage receipts — say what was not examined; incomplete is not a pass

> **Cycle:** DEV-245  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#109](https://github.com/sky2464/Agtoosa/issues/109) — Epic #84 — trust and safety  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

A reviewer that skips files and still says "clean" is dangerous. PullRaptor makes the requested scope explicit and checks it with receipts.

**Source:** PullRaptor coordinator-owned review contract and independent coverage receipts.

**Already in AgToosa (not to be duplicated):** Honest governance (DEV-059) covers metrics; reviews and audits do not report unexamined files, unresolved imports or parser limits.

---

## 2. Scope

- Every review, audit and guard run emits requested scope, analyzed set and a list of unexamined items with reasons (parse failure, unsupported language, size limit).
- A run with required items unexamined returns incomplete, not pass.
- Receipts independent of the worker that did the analysis.

---

## 3. Acceptance Criteria

- **AC-1**: A deliberately unparsable file shows up as unexamined and flips the result.
- **AC-2**: Receipt appears in JSON, SARIF and markdown.
- **AC-3**: No regression in clean runs.

---

## 4. Dependencies

DEV-244, EPIC-002 DEV-065.

---

## 5. Delivered

Docs: docs/exit-codes.md. Tests: tests/test_findings_and_verify.py.
