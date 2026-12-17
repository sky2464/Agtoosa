# DEV-223: Proposes, you approve — logged overrides of security and architecture concerns

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#79](https://github.com/sky2464/Agtoosa/issues/79)  
> **Note:** the original spec lives in a private repository; the criteria below are derived from the story title and the tracker issue.

---

## 1. Goal Contract

- **Outcome:** `agtoosa override propose|approve|revoke|list` records proposed overrides and only a person can approve them.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Agents can propose but approve and revoke need a person at a terminal.
- **AC-2**: Every override has a reason, an expiry of at most 90 days and an append-only log entry.
- **AC-3**: Approved records and the log are protected from agent edits.

## 3. Tasks

- [x] **Task 223.1**: Pending and approved stores
- [x] **Task 223.2**: Partitioning findings by active overrides
- [x] **Task 223.3**: Hook guard protection
- [x] **Task 223.4**: Tests

---

## 5. Delivered

Docs: docs/insight-tools.md. Tests: tests/test_insight.py.
