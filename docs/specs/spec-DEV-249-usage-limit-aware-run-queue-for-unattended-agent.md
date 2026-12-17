# DEV-249: Usage-limit-aware run queue for unattended agent work

> **Cycle:** DEV-249  
> **Wave:** 4 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** low  
> **Tracker:** [sky2464/Agtoosa#113](https://github.com/sky2464/Agtoosa/issues/113) — Epic #85 — cost-aware, resilient operations  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

Unattended agent runs hit subscription limits. A queue should pause, keep work, and resume rather than fail or burn retries.

**Source:** AtoBots dispatcher (concurrency limit, pause on usage limits, messages kept not lost).

**Already in AgToosa (not to be duplicated):** Autopilot governs agents but does not queue or schedule runs.

---

## 2. Scope

- Local queue for headless runs with a concurrency cap and per-run budgets.
- Detect limit errors, pause the queue until reset, then resume; nothing is dropped.
- `agtoosa queue status` shows waiting, running and paused reasons.

---

## 3. Acceptance Criteria

- **AC-1**: Simulated limit error pauses and resumes without losing items.
- **AC-2**: Concurrency cap is respected under test.
- **AC-3**: Queue survives restart.

---

## 4. Dependencies

DEV-248, DEV-251.

---

## 5. Delivered

Docs: docs/operations.md. Tests: tests/test_ops.py.
