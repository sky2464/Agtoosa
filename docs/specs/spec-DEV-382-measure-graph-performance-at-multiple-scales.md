# DEV-382: Measure graph performance at multiple scales

> **Cycle:** DEV-382  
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

- Outcome: Measure graph performance at multiple scales using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_scale_gate.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL generate deterministic small, medium and enterprise workloads and measure actual index, refresh and query performance with memory and correctness checks.
- **AC-2**: The product SHALL compare compatible runs and reject regressions, incomplete or incomparable data through a reproducible command.

## 3. Tasks

- [x] **Task 1.1**: Do: Measure graph performance at multiple scales. Change only: agtoosa/benchmark/scale_gate.py docs/scale-gate.md, tests/test_scale_gate.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_scale_gate.py -q passes (AC-1, AC-2).

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Measure graph performance at multiple scales | 1.1 | — | `agtoosa/benchmark/scale_gate.py`, `docs/scale-gate.md`, `tests/test_scale_gate.py` | `python -m pytest tests/test_scale_gate.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec d1c1db34365d), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_scale_gate.py -q` passed (exit 0)
