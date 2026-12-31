# DEV-385: Choose eligible agents within hard limits

> **Cycle:** DEV-385  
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

- Outcome: Choose eligible agents within hard limits using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_agent_routing.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL rank eligible agents by role, complexity, suitability, history, context, availability and cost with explainable manual overrides and independent review.
- **AC-2**: The product SHALL enforce privacy, attempt, token, time and spend ceilings across fallback and retry, including rate limits and concurrent reservations.

## 3. Tasks

- [x] **Task 1.1**: Do: Choose eligible agents within hard limits. Change only: agtoosa/workflow/agent_routing.py, tests/test_agent_routing.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_agent_routing.py -q passes (AC-1, AC-2).

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Choose eligible agents within hard limits | 1.1 | — | `agtoosa/workflow/agent_routing.py`, `tests/test_agent_routing.py` | `python -m pytest tests/test_agent_routing.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec d0d70ab64123), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_agent_routing.py -q` passed (exit 0)
