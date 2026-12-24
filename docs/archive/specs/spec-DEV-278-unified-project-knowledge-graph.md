# DEV-278: Unified project knowledge graph

> **Cycle:** DEV-278
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

Code, specs, plan items, decisions, evidence, agent runs and PRs live in separate stores or files. A person or agent cannot ask one question such as "which code, tests, decisions and runs support this story, and what changed since?" and get one cited answer.

---

## 1. Goal Contract

- Outcome: One graph answers cross-artifact questions about the project, with every answer cited and marked current or stale.
- Success proof: `agtoosa query` and the MCP `ask` tool answer the five canonical questions in `tests/test_project_graph.py` with citations and no uncited claim.

## 2. Acceptance Criteria

- **AC-1**: The graph gains first-class nodes for decision, plan item, agent run, PR and evidence record, linked to the code, spec, criterion and test nodes they touch (edges `decides`, `plans`, `ran`, `reviews`, `proves`).
- **AC-2**: `agtoosa query project "<question>"` and the MCP server return a cited answer with each citation carrying a freshness flag (current, stale, unknown) from the index run.
- **AC-3**: Manual records (decisions, evidence, notes) survive re-indexing and are never replaced by a failed extraction (builds on DEV-066 and DEV-273).
- **AC-4**: Studio gets a Project lens that shows one story's full chain: spec, criteria, tasks, code, tests, runs, PRs, decisions.

## 3. Tasks

- [x] **Task 1.1**: Add node and edge kinds and the store migration in `agtoosa/graph/store.py`; keep the core dependency-free.
- [x] **Task 1.2**: Ingest decisions, plan items, PRs and run records from `docs/`, `docs/plan/` and `.agtoosa/` into the graph.
- [x] **Task 1.3**: Add the `query project` command and MCP tool with freshness-flagged citations.
- [x] **Task 1.4**: Add the Studio Project lens and tests incl. failure paths (missing sources, stale index).

## 4. Dependencies

DEV-273, DEV-066. Pillar: Pillar 1: graph knowledge for the project.

## 5. Evidence

- `tests/test_project_graph.py` answers the five canonical questions with citations and checks the freshness flags, survival across clean rebuilds, failed extraction, the CLI, the MCP tool and the Studio lens.
- Usage and record formats: [project-graph.md](../project-graph.md).

## Approval

- 2026-12-23: approved by Navid (spec 1cd5d014d95e)
