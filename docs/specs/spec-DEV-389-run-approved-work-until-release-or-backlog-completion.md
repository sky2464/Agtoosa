# DEV-389: Run approved work until release or backlog completion

> **Cycle:** DEV-389  
> **Status:** Build-ready  
> **Target version:** 0.1.0  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Existing graph, workflow and evidence APIs must remain compatible with offline use.

### Asked and answered

- **Q1**: Which direction? **Answer:** "1 and 3" (trusted engineering and autonomous development).
- **Q2**: How should agents run? **Answer:** "C with options if wanted flly automate possible" (hybrid, policy-driven, full automation optional).

### Assumptions

- **Assumptions accepted by the person:** "do all and don't stop untill no tasks left and shiped". Use local-first privacy, simulated provider tests and mandatory delivery gates.

## 1. Goal Contract

- Outcome: Run approved work until release or backlog completion using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_verified_loop.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL connect next auto --until release or backlog-empty to dependency-aware dispatch, bounded repair, checkpoint recovery, independent review and evidence.
- **AC-2**: The product SHALL gate integration and publication on explicit full-auto permissions and passing revision-bound CI, stopping safely on errors or changed state.

## 3. Tasks

- [x] **Task 1.1**: Do: Run approved work until release or backlog completion. Change only: agtoosa/workflow/verified_loop.py agtoosa/cli/next_cmd.py agtoosa/cli/commands/workflow.py docs/verified-loop.md, tests/test_verified_loop.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_verified_loop.py -q passes (AC-1, AC-2).

## 4. Dependencies

- Depends on: DEV-383, DEV-387, DEV-388.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Run approved work until release or backlog completion | 1.1 | — | `agtoosa/workflow/verified_loop.py`, `agtoosa/cli/next_cmd.py`, `agtoosa/cli/commands/workflow.py`, `docs/verified-loop.md`, `tests/test_verified_loop.py` | `python -m pytest tests/test_verified_loop.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec a138793477e2), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_verified_loop.py -q` passed (exit 0)
