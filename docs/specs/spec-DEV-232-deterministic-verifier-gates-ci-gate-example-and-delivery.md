# DEV-232: Deterministic verifier gates, CI gate example and delivery evidence profiles

> **Cycle:** DEV-232  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#96](https://github.com/sky2464/Agtoosa/issues/96) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

A deterministic verifier turns claims into checks: docs match plan, evidence files still match recorded fingerprints, profiles declare how much assurance each change class needs.

**Source:** AgToosa-legacy [docs/agtoosa-verify.sh](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/agtoosa-verify.sh), [docs/AgToosa_Evidence_Provenance.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Evidence_Provenance.md), [docs/agtoosa-gate.yml.example](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/agtoosa-gate.yml.example); evidence profiles.

**Already in AgToosa (not to be duplicated):** `ship verify` proves story to test to evidence. No profile config, no fingerprinted evidence ledger, no CI example for the gate suite.

---

## 2. Scope

- `agtoosa verify` runs a numbered gate suite (plan integrity, spec drift, evidence present, evidence fingerprints unchanged, release gate) with stable exit codes and JSON.
- `.agtoosa/evidence.yml` assurance levels per change class; ledger entries carry content hashes and an optional repo snapshot.
- Ship a reusable GitHub Actions workflow example.

---

## 3. Acceptance Criteria

- **AC-1**: Tampering with a cited evidence file fails the fingerprint gate.
- **AC-2**: Each gate is individually runnable and documented.
- **AC-3**: CI example passes on this repo.
- **AC-4**: Output is SARIF-compatible via DEV-244.

---

## 4. Dependencies

#73 evidence decision core (this story supplies gates and CI around it), #46 plan integrity.

---

## 5. Delivered

Docs: docs/verify-gates.md. Tests: tests/test_findings_and_verify.py.
