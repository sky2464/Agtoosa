# DEV-247: Threat modeling, SBOM and PII redaction in the lifecycle

> **Cycle:** DEV-247  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#111](https://github.com/sky2464/Agtoosa/issues/111) — Epic #84 — trust and safety  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Security-by-design belongs in the spec and ship phases, not only in a scanner: model threats while writing the spec, produce a software bill of materials at release, redact personal data in logs and contexts.

**Source:** AgenToosa2 framework (STRIDE threat modeling, SBOM generation, PII redaction, observability by default).

**Already in AgToosa (not to be duplicated):** Secret redaction and attestation exist. No STRIDE section, SBOM output or PII rule set.

---

## 2. Scope

- Spec template gains a STRIDE table that review checks for coverage of each trust boundary.
- `agtoosa sbom` emits CycloneDX from lockfiles and manifests; ship attaches it.
- PII patterns extend redaction for contexts, logs and exports; observability checklist (structured logs, tracing) in spec and review.

---

## 3. Acceptance Criteria

- **AC-1**: SBOM validates against the CycloneDX schema.
- **AC-2**: Review flags specs with an empty STRIDE table for new boundaries.
- **AC-3**: PII redaction tests cover common patterns.

---

## 4. Dependencies

#64 security validation, #62 dependency freshness.

---

## 5. Delivered

Docs: docs/untrusted-input.md. Tests: tests/test_untrusted_and_compliance_docs.py.
