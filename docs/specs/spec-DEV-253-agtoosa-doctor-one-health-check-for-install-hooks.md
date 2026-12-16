# DEV-253: `agtoosa doctor` — one health check for install, hooks, graph, adapters and state

> **Cycle:** DEV-253  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** medium  
> **Tracker:** [sky2464/Agtoosa#117](https://github.com/sky2464/Agtoosa/issues/117) — Epic #85 — cost-aware, resilient operations  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

One command that answers "is this install healthy" saves support time and gives agents a safe first step.

**Source:** AtoBots `cb doctor`; Flight Control health drift check.

**Already in AgToosa (not to be duplicated):** `agtoosa version` shows diagnostics; #44 plans a post-update health check.

---

## 2. Scope

- Checks: install and PATH conflicts, version, hooks and guard daemon, graph freshness, adapter files, state schema versions, writable paths.
- Each failed check prints a fix; `--json` for CI.
- Refuses to run migrations when state is from a newer version.

---

## 3. Acceptance Criteria

- **AC-1**: Doctor on a broken fixture lists each problem and fix.
- **AC-2**: Zero false alarms on a clean install.
- **AC-3**: JSON schema documented.

---

## 4. Dependencies

#44, #55.

---

## 5. Delivered

Docs: docs/doctor.md. Tests: tests/test_platform_tools.py.
