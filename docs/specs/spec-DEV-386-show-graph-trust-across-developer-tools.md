# DEV-386: Show graph trust across developer tools

> **Cycle:** DEV-386  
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

- Outcome: Show graph trust across developer tools using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_trust_clients.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL expose the versioned report through CLI JSON and MCP with equivalent results and backward compatibility.
- **AC-2**: The product SHALL display actionable confidence and freshness in Studio and the editor with honest unavailable states.

## 3. Tasks

- [x] **Task 1.1**: Do: Show graph trust across developer tools. Change only: agtoosa/cli/commands/graph.py agtoosa/cli/graph_cmd.py agtoosa/mcp/ agtoosa/graph/web/ agtoosa/graph/visualizer.py extension/, tests/test_trust_clients.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_trust_clients.py -q passes (AC-1, AC-2).

## 4. Dependencies

- Depends on: DEV-381.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Show graph trust across developer tools | 1.1 | — | `agtoosa/cli/commands/graph.py`, `agtoosa/cli/graph_cmd.py`, `agtoosa/mcp/`, `agtoosa/graph/web/`, `agtoosa/graph/visualizer.py`, `extension/`, `tests/test_trust_clients.py` | `python -m pytest tests/test_trust_clients.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 5eb11fb3e77c), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_trust_clients.py -q` passed (exit 0)
