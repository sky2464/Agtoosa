# DEV-250: Zero-token live status for agent runs

> **Cycle:** DEV-250  
> **Wave:** 4 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Priority:** low  
> **Tracker:** [sky2464/Agtoosa#114](https://github.com/sky2464/Agtoosa/issues/114) — Epic #85 — cost-aware, resilient operations  
> **Mirror:** the GitHub issue and this file carry the same story; edit both when it changes.

---

## 1. Problem Statement

While an agent works, people want a peek at what it is doing without spending tokens or leaking details.

**Source:** AtoBots Telegram status peek (plain-language status at no model cost).

**Already in AgToosa (not to be duplicated):** Nothing; hooks (#55) will see tool events.

---

## 2. Scope

- Hook-driven status line from tool events using a fixed vocabulary (reading files, running tests, editing).
- Never shows file names, commands or message text; failure in the status path is silent and never blocks work.
- Sinks: terminal status line and optional webhook.

---

## 3. Acceptance Criteria

- **AC-1**: No model calls are made for status (asserted).
- **AC-2**: A broken sink does not break the run.
- **AC-3**: Vocabulary is fixed and documented.

---

## 4. Dependencies

#55.

---

## 5. Delivered

Docs: docs/operations.md. Tests: tests/test_ops.py.
