# DEV-251: Scheduled maintainer routine — multi-repo review with circuit breaker and cross-run memory

> **Cycle:** DEV-251  
> **Wave:** 4 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#115](https://github.com/sky2464/Agtoosa/issues/115) — Epic #85 — cost-aware, resilient operations  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

A scheduled agent reviewing several repos needs guardrails: a cap on open PRs per repo, a circuit breaker for backlogged repos, exactly one repo carrying fix work per run, and a state file because the run has no memory.

**Source:** DreamToosa control plane (daily multi-repo review, per-repo caps, fix rotation, state across runs).

**Already in AgToosa (not to be duplicated):** #45 covers multi-project workspaces and propagation of updates; nothing schedules recurring review.

---

## 2. Scope

- Manifest of target repos with profile, visibility and `max_open_prs`; validator rejects inconsistent manifests.
- Runs read-only review resuming from last reviewed commit, deduped issue filing with per-repo caps, one fix PR per run by rotation.
- State file committed with the report; public repos never receive private details in reports.

---

## 3. Acceptance Criteria

- **AC-1**: Circuit breaker blocks writes to a repo over its cap (test).
- **AC-2**: State resumes from the last sha.
- **AC-3**: Manifest validator is part of CI.

---

## 4. Dependencies

#45, DEV-246.

---

## 5. Delivered

Docs: docs/operations.md. Tests: tests/test_ops.py.
