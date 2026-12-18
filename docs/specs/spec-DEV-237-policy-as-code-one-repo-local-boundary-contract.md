# DEV-237: Policy-as-code — one repo-local boundary contract for paths, tools, network, secrets and approvals

> **Cycle:** DEV-237  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done    
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#101](https://github.com/sky2464/Agtoosa/issues/101) — Epic #82 — port the legacy workflow pack  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

One versioned file should say what agents may touch, run, reach and approve, so spec, build, review, handoff and import all consult the same boundaries.

**Source:** AgToosa-legacy [docs/AgToosa_GovernancePolicy.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_GovernancePolicy.md), [docs/AgToosa_Hooks.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Hooks.md), [docs/AgToosa_Governance.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/AgToosa_Governance.md).

**Already in AgToosa (not to be duplicated):** Workspace-boundary checks and secret redaction are hard-coded in the engine; guardrails are prose in AGENTS.md.

---

## 2. Scope

- `.agtoosa/policy.yml` with allowed paths, tools, network, secrets handling, approval requirements and risky actions; schema versioned.
- `agtoosa policy check` evaluates a planned action; hooks (#55) call it before tool use.
- Honest claim boundary: states which rules are enforced by hooks and which are only instructed.

---

## 3. Acceptance Criteria

- **AC-1**: A denied path or command is blocked by the hook with a clear reason.
- **AC-2**: Policy schema has a migration path.
- **AC-3**: Docs list enforced vs advisory per platform.

---

## 4. Dependencies

#55 hooks.

---

## 5. Delivered

See [policy.md](../policy.md). Tests: `tests/test_policy.py`.
