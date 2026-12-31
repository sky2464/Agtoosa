# DEV-384: Run command and native providers under one privacy policy

> **Cycle:** DEV-384  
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

- Outcome: Run command and native providers under one privacy policy using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_hybrid_agents.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL support command agents and native OpenAI, Anthropic, Gemini, OpenRouter, custom and local compatible endpoints through the existing agent request and result contract.
- **AC-2**: The product SHALL enforce local-first offline and restricted modes, explicit external consent and allowlists, redaction, safe credential handles, bounded output and verified patch application in isolated lanes.

## 3. Tasks

- [x] **Task 1.1**: Do: Run command and native providers under one privacy policy. Change only: agtoosa/workflow/hybrid_agents.py docs/hybrid-agents.md, tests/test_hybrid_agents.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_hybrid_agents.py -q passes (AC-1, AC-2).

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Run command and native providers under one privacy policy | 1.1 | — | `agtoosa/workflow/hybrid_agents.py`, `docs/hybrid-agents.md`, `tests/test_hybrid_agents.py` | `python -m pytest tests/test_hybrid_agents.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec a07b415e889f), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_hybrid_agents.py -q` passed (exit 0)
