# DEV-387: Connect policy routing to isolated agent runs

> **Cycle:** DEV-387  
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

- Outcome: Connect policy routing to isolated agent runs using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_routed_dispatch.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL use configured hybrid agents in real worktree dispatch with explicit overrides, role routing and bounded fallback.
- **AC-2**: The product SHALL record redacted decisions, charge attempts and preserve legacy operation without weakening isolation, privacy or tests.

## 3. Tasks

- [x] **Task 1.1**: Do: Connect policy routing to isolated agent runs. Change only: agtoosa/workflow/dispatch.py agtoosa/workflow/routed_dispatch.py docs/routed-dispatch.md, tests/test_routed_dispatch.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_routed_dispatch.py -q passes (AC-1, AC-2).

## 4. Dependencies

- Depends on: DEV-384, DEV-385.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Connect policy routing to isolated agent runs | 1.1 | — | `agtoosa/workflow/dispatch.py`, `agtoosa/workflow/routed_dispatch.py`, `docs/routed-dispatch.md`, `tests/test_routed_dispatch.py` | `python -m pytest tests/test_routed_dispatch.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 88ade99e7a68), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_routed_dispatch.py -q` passed (exit 0)
