# DEV-390: Qualify the verified delivery release

> **Cycle:** DEV-390  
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

- Outcome: Qualify the verified delivery release using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_release_qualification.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL exercise an offline end-to-end fixture across the integrated product including blocked and successful delivery.
- **AC-2**: The product SHALL document operator setup, limitations, recovery and measured scale results and verify release compatibility.

## 3. Tasks

- [x] **Task 1.1**: Do: Qualify the verified delivery release. Change only: docs/architecture/verified-delivery.md README.md, tests/test_release_qualification.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_release_qualification.py -q passes (AC-1, AC-2).

## 4. Dependencies

- Depends on: DEV-381, DEV-382, DEV-383, DEV-384, DEV-385, DEV-386, DEV-387, DEV-388, DEV-389.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Qualify the verified delivery release | 1.1 | — | `docs/architecture/verified-delivery.md`, `README.md`, `tests/test_release_qualification.py` | `python -m pytest tests/test_release_qualification.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 9e107c81ccc9), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_release_qualification.py -q` passed (exit 0)
