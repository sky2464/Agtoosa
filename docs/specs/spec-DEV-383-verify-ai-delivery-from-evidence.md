# DEV-383: Verify AI delivery from evidence

> **Cycle:** DEV-383  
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

- Outcome: Verify AI delivery from evidence using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_delivery_verdict.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL bind acceptance evidence to the current story, revision and criteria, rejecting stale, missing or failed tests.
- **AC-2**: The product SHALL require independent review, architecture and CI results for the exact revision and explain every blocked decision.

## 3. Tasks

- [x] **Task 1.1**: Do: Verify AI delivery from evidence. Change only: agtoosa/workflow/delivery_verdict.py, tests/test_delivery_verdict.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_delivery_verdict.py -q passes (AC-1, AC-2).

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Verify AI delivery from evidence | 1.1 | — | `agtoosa/workflow/delivery_verdict.py`, `tests/test_delivery_verdict.py` | `python -m pytest tests/test_delivery_verdict.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 272c5f9e31ce), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_delivery_verdict.py -q` passed (exit 0)
