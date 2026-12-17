# DEV-246: Untrusted-input safety for PR bot and repair — injection-safe rendering and fork isolation

> **Cycle:** DEV-246  
> **Wave:** 3 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#110](https://github.com/sky2464/Agtoosa/issues/110) — Epic #84 — trust and safety  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

PR titles, bodies, code comments and filenames are attacker-controlled. Anything fed to an agent or rendered into markdown must be treated as hostile, and fork PRs must never see publisher credentials.

**Source:** PullRaptor security and architecture contract.

**Already in AgToosa (not to be duplicated):** `ci pr-bot` posts sticky comments and `ci repair` commits patches; no documented handling of hostile text or fork PRs.

---

## 2. Scope

- Sanitise and bound untrusted text before it enters prompts or comments; neutralise markdown and mention injection.
- Analysis runs credential-free for fork PRs; publishing is a separate step that re-validates head, base and policy before posting.
- Idempotent comment updates and retry reconciliation; repair never runs on fork PRs without maintainer approval.

---

## 3. Acceptance Criteria

- **AC-1**: Fixture PR with injection payloads produces inert output.
- **AC-2**: Publishing after a force-push is refused with a drift error.
- **AC-3**: Fork PR path has no access to tokens (asserted).

---

## 4. Dependencies

#24 delivered pr-bot, DEV-243.

---

## 5. Delivered

Docs: docs/untrusted-input.md. Tests: tests/test_untrusted_and_compliance_docs.py.
