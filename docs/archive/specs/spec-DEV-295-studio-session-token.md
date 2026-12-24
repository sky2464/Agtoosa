# DEV-295: Require a session token for Studio writes

> **Cycle:** DEV-295
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-006](epic-006-safe-visible-agent-runs.md)

---

## Problem Statement

Studio checks the Host and Origin headers, which stops other web pages, but it has no login. Any process on the machine, including an agent or another local user, can call the endpoints that prune code, decouple modules, roll back files or install hooks.

---

## 1. Goal Contract

- Outcome: Only the page Studio opened for this launch can change anything or read run data.
- Success proof: `tests/test_studio_auth.py` shows every write refused without the token and accepted with it.

## 2. Acceptance Criteria

- **AC-1**: Each `graph view --serve` launch makes a random token of at least 32 bytes, held in memory only and never written to the workspace.
- **AC-2**: Every `POST` endpoint, and every endpoint that returns run logs, diffs or approvals, refuses a request without a valid token, compared in constant time. The existing Host, Origin, loopback and content-type checks stay.
- **AC-3**: The token reaches the page in the URL fragment that Studio prints and opens. It is never embedded in served HTML, sent in a query string or logged, so fetching `/` does not reveal it.
- **AC-4**: A page opened without the token still browses the graph and says plainly that changes need the link Studio printed.
- **AC-5**: `docs/threat-model-approvals.md` states what the token does not stop: a process that can read the person's terminal, browser or memory.

## 3. Tasks

- [x] **Task 1.1**: Token creation and checks in `agtoosa/graph/server.py`.
- [x] **Task 1.2**: A shared request helper in `agtoosa/graph/web/js/` and the launch link in `agtoosa/cli/graph_cmd.py`.
- [x] **Task 1.3**: Tests in `tests/test_studio_auth.py`, including wrong, missing and replayed-after-restart tokens.

## 4. Dependencies

DEV-292.

## 5. Notes

Graph browsing stays open, because the page embeds the graph data. Protecting reads is out of scope.

## Approval

- 2026-12-23: approved by Navid (spec c97bef7883c5)
