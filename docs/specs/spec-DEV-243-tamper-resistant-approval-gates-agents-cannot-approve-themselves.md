# DEV-243: Tamper-resistant approval gates — agents cannot approve themselves

> **Cycle:** DEV-243  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done    
> **Priority:** high  
> **Tracker:** [sky2464/Agtoosa#107](https://github.com/sky2464/Agtoosa/issues/107) — Epic #84 — trust and safety  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

AtoBots found its owner-only rules rested on an environment variable and database rows any process could write. A bot could pass an owner check by unsetting a variable or writing a file. Approval gates are only real if the agent cannot satisfy them.

**Source:** AtoBots owner-gate hardening (review findings S2 to S7).

**Already in AgToosa (not to be duplicated):** #79 specifies logged overrides ("proposes, you approve") and guard hooks check status; nothing stops an agent from writing the approval itself.

---

## 2. Scope

- Approvals are produced only through a human channel (interactive TTY prompt or a signed approval record) and verified on read.
- Caller identity function that distinguishes human CLI, agent session and hook; spoofing by env var or file write is covered by tests.
- Approval records bind to story, phase and content hash so they cannot be replayed on changed content.

---

## 3. Acceptance Criteria

- **AC-1**: An agent session that writes the approval file or sets an env var is rejected.
- **AC-2**: Approval for spec v1 does not unlock spec v2.
- **AC-3**: Threat model lists remaining bypasses honestly.

---

## 4. Dependencies

#55, #79, DEV-237.

---

## 5. Delivered

See [threat-model-approvals.md](../threat-model-approvals.md). Tests: `tests/test_approvals.py`.

> **Update (2026-12-18):** Spec approval no longer requires a human at a TTY. `agtoosa spec approve` records a signed, content-bound approval and defaults the approver to git user.name or the OS user. Deploy, maintenance, checkpoint, override and protected memory gates keep the human-only check. See the updated threat model.
