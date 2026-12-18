# DEV-200: Rules enforced by hooks, not prose — one guard layer for Claude, Cursor and Codex

> **Cycle:** DEV-200  
> **Status:** ✅ Done  
> **Type:** story

---

## 1. Goal Contract

- Outcome: The agent-host hook guard checks tool calls before they run, in one layer shared by installed agent hosts.
- Success proof: `agtoosa hook pre-tool-use` returns allow or deny with a stable reason and tests cover blocked writes and allowed commands.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa hook pre-tool-use` returns a deny decision with a stable reason code for protected state writes and returns allow for a safe read command.

## 3. Tasks

- [x] **Task 1.1**: Implement the hook guard in `agtoosa/workflow/hook_guard.py` and `agtoosa/cli/hook_cmd.py` with tests.

## 4. Dependencies

DEV-237 policy-as-code and DEV-243 approval records.

## 5. Delivered

Docs: docs/policy.md. Tests: tests/test_guard.py, tests/test_approvals.py.
