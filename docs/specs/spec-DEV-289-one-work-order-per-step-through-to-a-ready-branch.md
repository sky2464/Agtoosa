# DEV-289: One work order per step, through to a ready branch

> **Cycle:** DEV-289  
> **Status:** Build-ready  
> **Type:** story  
> **Epic:** [EPIC-005](epic-005-one-connected-product.md)

---

## Problem Statement

Next step, context pack, affected tests, role routing, budget and dispatch are separate commands, so an agent has to know they exist and join them. Dispatch needs a hand-written `.agtoosa/dispatch.json` and has not been run with a real coding agent. Nothing records whether a context pack held the files the task needed.

---

## 1. Goal Contract

- Outcome: One command takes an approved story to a branch ready for review, and each finished task teaches the optimizer.
- Success proof: `tests/test_work_order.py` takes a fixture story from approved to ready-to-ship with `next auto` and the fake adapter; one story run with a real coding agent is recorded, pass or fail.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa next --json` returns one work order that contains the story, task, linked criteria, context pack with its certified ratio, affected tests, role, budget and the exact completion command.
- **AC-2**: The whole work order is at most the configured slice budget (6,000 model tokens by default) and lists what was left out.
- **AC-3**: `agtoosa next auto` sends the approved story through the DEV-281 dispatcher, runs the readiness check and writes a draft PR text; tests show it never pushes, merges, releases or deploys.
- **AC-4**: `agtoosa onboard` detects installed AI command-line tools and offers a dispatch preset for each supported one; a preset is written only after the person accepts, and never contains a flag that turns off the tool's permission checks.
- **AC-5**: Two packages run in parallel only when their files and direct dependents do not overlap in the graph; an unresolved link in either package makes them run one at a time, and the reason is printed.
- **AC-6**: Each finished task records duration, model tokens, changed files and pack hit share (the share of changed files that were in the pack); a value that cannot be read is recorded as unknown, never as zero.
- **AC-7**: `agtoosa status` shows pack hit share and tokens per finished task with the number of tasks behind each; after at least 10 tasks it proposes a budget change that applies only when a person accepts it.
- **AC-8**: A signed spec approval records how it was made (terminal, Studio or agent), `next auto` prints that before it starts, existing approval records still verify, and a policy setting makes dispatch refuse approvals made by an agent.
- **AC-9**: One small story is completed with a real coding agent, and its tokens, duration, hit share and result are checked in as evidence whether it passes or fails.

## 3. Tasks

- [x] **Task 1.1**: Add the shared project snapshot and the work-order structure from existing functions (AC-1).
- [x] **Task 1.2**: Fit the work order to the slice budget with an exclusion list (AC-2).
- [x] **Task 1.3**: Record how an approval was made, with the policy setting and a compatibility test for old records (AC-8).
- [x] **Task 1.4**: Add `next auto` over the dispatcher, readiness check and draft PR text, with approval-boundary tests (AC-3).
- [x] **Task 1.5**: Add the graph overlap check for parallel packages (AC-5).
- [x] **Task 1.6**: Add dispatch presets to `onboard` and `doctor` (AC-4).
- [x] **Task 1.7**: Record measurements on task completion, including unknown values, and feed the re-ranker (AC-6).
- [x] **Task 1.8**: Show measurements in status and add the budget proposal with accept and ignore (AC-7).
- [x] **Task 1.9**: Run one story with a real coding agent and check in the evidence (AC-9).

### Files

- `agtoosa/workflow/project_state.py` (new), `agtoosa/workflow/work_order.py` (new), `agtoosa/workflow/run_metrics.py` (new)
- `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/agent_adapters.py`, `agtoosa/workflow/work_packages.py`, `agtoosa/workflow/next_router.py`, `agtoosa/workflow/onboard.py`, `agtoosa/workflow/doctor.py`
- `agtoosa/security/approvals.py`, `agtoosa/security/policy.py`, `agtoosa/workflow/spec_authoring.py`, `agtoosa/cli/next_cmd.py`, `agtoosa/cli/main.py`
- `tests/test_work_order.py` (new), `tests/test_run_metrics.py` (new), `docs/agent-runs.md`, `docs/threat-model-approvals.md`

### Design notes

- `project_state.py` builds the one snapshot (next step, graph health, plan, runs, waiting decisions) that CLI, MCP and Studio render. No view computes its own next step.
- Reuse `edit_guard.select_tests`, `roles.route`, `lean_budget.slice_context`, `rerank_by_feedback` and the readiness check in `ship_phase.py`.
- The person opens the pull request. `next auto` stops at `agtoosa/story/DEV-n`.
- Logging: local records in `.agtoosa/` hold story, task, duration, token counts, workspace-relative paths and hit share. They hold no prompts, source text or credentials, and nothing is sent over the network by Agtoosa.

### Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Spec and code text to work order | Tampering: text in a file poses as an instruction to the agent | Quoted content is marked untrusted through the existing untrusted-input handling |
| Work order to approval gates | Elevation of privilege: an agent approves its own work | Work orders contain no approval command; the approval records how it was made; policy can refuse agent approvals |
| Session data to records | Information disclosure: prompts or secrets are copied | Only counts, durations and workspace-relative paths are stored |
| Task completion | Spoofing: a completion names another story | Completion checks story and task ids against the spec |
| Measured results | Repudiation: a record cannot be traced | Each record holds story, task, time and commit id |
| Dispatch and record store | Denial of service: runs or records grow without limit | Existing time and token budgets apply; oldest records are removed first |
| Agent process | Elevation of privilege: the agent acts outside its worktree | Existing guards detect and refuse; they are not an OS sandbox, as `docs/agent-runs.md` states |

## 4. Dependencies

- DEV-287 and DEV-288.
- Builds on DEV-281, DEV-282 and DEV-286 (delivered).

## Approval

- 2026-12-23: approved by Navid (spec e661a80c77e7)

## Evidence

- 2026-12-23 Task 1.1: `.venv/bin/python -m pytest tests/test_work_order.py tests/test_next_router.py -q` passed (exit 0)
- 2026-12-23 Task 1.2: `.venv/bin/python -m pytest tests/test_work_order.py tests/test_next_router.py -q` passed (exit 0)
- 2026-12-23 Task 1.3: `.venv/bin/python -m pytest tests/test_approvals.py tests/test_policy.py tests/test_orchestration.py tests/test_spec_authoring.py -q` passed (exit 0)
- 2026-12-23 Task 1.4: `.venv/bin/python -m pytest tests/test_work_order.py tests/test_orchestration.py tests/test_next_router.py -q` passed (exit 0)
- 2026-12-23 Task 1.5: `.venv/bin/python -m pytest tests/test_orchestration.py tests/test_delivery.py tests/test_work_order.py -q` passed (exit 0)
- 2026-12-23 Task 1.6: `.venv/bin/python -m pytest tests/test_onboard.py tests/test_verified_workflow_c.py tests/test_verified_cli_a.py -q` passed (exit 0)
- 2026-12-23 Task 1.7: `.venv/bin/python -m pytest tests/test_run_metrics.py tests/test_orchestration.py tests/test_build_loop.py -q` passed (exit 0)
- 2026-12-23 Task 1.8: `.venv/bin/python -m pytest tests/test_run_metrics.py tests/test_build_loop.py tests/test_cli.py -q` passed (exit 0)
- 2026-12-23 Task 1.9: `.venv/bin/python -m pytest tests/test_work_order.py tests/test_run_metrics.py tests/test_onboard.py -q` passed (exit 0)
