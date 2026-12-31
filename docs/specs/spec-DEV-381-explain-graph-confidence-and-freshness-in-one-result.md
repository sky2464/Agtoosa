# DEV-381: Explain graph confidence and freshness in one result

> **Cycle:** DEV-381  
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

- Outcome: Give every client the same versioned account of graph quality.
- Success proof: Run python -m pytest tests/test_trust_report.py -q

## 2. Acceptance Criteria

- **AC-1**: The report SHALL show provenance, coverage, unresolved references and freshness with actionable reasons.
- **AC-2**: Missing, stale or partial data SHALL never be reported as complete or certain.

## 3. Tasks

- [x] **Task 1.1**: Compute and test a shared trust report in agtoosa/graph/trust_report.py with tests/test_trust_report.py (AC-1, AC-2).

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Compute graph trust | 1.1 | — | `agtoosa/graph/trust_report.py`, `tests/test_trust_report.py` | `python -m pytest tests/test_trust_report.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 1b33ad25aec4), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_trust_report.py -q` passed (exit 0)
