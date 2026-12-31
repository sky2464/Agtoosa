# DEV-388: Control automation scope and checkpoints

> **Cycle:** DEV-388  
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

- Outcome: Control automation scope and checkpoints using existing project contracts and no mandatory dependencies.
- Success proof: Run python -m pytest tests/test_autonomy_controls.py -q

## 2. Acceptance Criteria

- **AC-1**: The product SHALL expose observe, assist, build, supervised, autonomous and full-auto with safe defaults and global, repository, story and run scopes.
- **AC-2**: The product SHALL persist validated checkpoints and notifications with pause, resume and stop controls that cannot be elevated by tracked repository files.

## 3. Tasks

- [x] **Task 1.1**: Do: Control automation scope and checkpoints. Change only: agtoosa/workflow/autonomy.py agtoosa/cli/commands/autonomy.py agtoosa/cli/registry.py docs/autonomy.md, tests/test_autonomy_controls.py. Leave alone: unrelated workflows. Done when python -m pytest tests/test_autonomy_controls.py -q passes (AC-1, AC-2).

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Control automation scope and checkpoints | 1.1 | — | `agtoosa/workflow/autonomy.py`, `agtoosa/cli/commands/autonomy.py`, `agtoosa/cli/registry.py`, `docs/autonomy.md`, `tests/test_autonomy_controls.py` | `python -m pytest tests/test_autonomy_controls.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 4c7fcc3d3e04), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_autonomy_controls.py -q` passed (exit 0)
