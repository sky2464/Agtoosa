# DEV-244: SARIF 2.1.0 output and a stable exit-code contract

> **Cycle:** DEV-244  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#108](https://github.com/sky2464/Agtoosa/issues/108) — Epic #84 — trust and safety  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Findings should land in GitHub code scanning and other tools, and CI needs unambiguous exit codes where "could not finish" differs from "found a problem".

**Source:** PullRaptor canonical JSON, SARIF 2.1.0 and exit codes (0 clean, 1 blocker, 2 incomplete, 3 tool error).

**Already in AgToosa (not to be duplicated):** JSON output exists; no SARIF anywhere in the engine. Exit codes are ad hoc.

---

## 2. Scope

- `--format sarif` for review, guard, audit, dead-code and verifier gates.
- Documented exit codes: 0 complete clean, 1 configured blocker, 2 required analysis incomplete, 3 tool or input failure.
- Stable rule ids and fingerprints so alerts do not churn.

---

## 3. Acceptance Criteria

- **AC-1**: Output validates against the SARIF 2.1.0 schema.
- **AC-2**: GitHub code scanning upload works in the example workflow.
- **AC-3**: Incomplete analysis never exits 0.

---

## 4. Dependencies

DEV-245.

---

## 5. Delivered

Docs: docs/exit-codes.md. Tests: tests/test_findings_and_verify.py.
