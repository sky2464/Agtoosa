# Epic EPIC-004: End-State Knowledge OS

**Status:** All stories merged (2026-12-23). The DEV-281 dispatcher has been tested with a fake adapter only; a run with a real coding agent is DEV-289 AC-9. Follow-on: [EPIC-005](epic-005-one-connected-product.md).
**Milestone:** 22 — from a graph tool to a project operating system and a scanner for other projects.
**Parent roadmap:** [Master Plan](../Master-Plan.md), Wave 7.
**Predecessors:** [EPIC-001](epic-001-trusted-knowledge-intelligence.md), [EPIC-002](epic-002-measured-parity-and-knowledge-coverage.md). EPIC-003 stories DEV-273 to DEV-276 are delivered.
**Children:** DEV-278–DEV-286.

## 1. Goal and end state

When this epic closes, Agtoosa is five things at once, in one engine:

1. **Graph knowledge for the project.** Code, specs, plans, decisions, evidence, agent runs and PRs sit in one graph and answer cross-artifact questions with citations and freshness.
2. **Spec-driven solution.** An approved spec owns the code it changes. A change with no owner, or a criterion that lost its proof, cannot merge.
3. **Agentic, automated project management.** An agent keeps the plan true from repository events, reports blockers, proposes the next story and dispatches bounded agent runs. People keep every binding action.
4. **Agentic coding optimizer.** Agents get the smallest sufficient context, guard rails before and after edits, and measured token and success results.
5. **AI scanner for other projects.** `agtoosa scan` builds a graph and an actionable report for any repository without changing it, safely, and can track many repositories over time.

Governing decisions carry over: accuracy before breadth, offline code indexing, optional configured cloud enrichment, a dependency-free core, workspace boundaries and secret redaction, and one PR per epic or spec. Publishing (#27) stays backlogged and is not a dependency.

## 2. Child specifications

| Order | Story | Pillar | Title | Depends on |
|---|---|---|---|---|
| 1 | DEV-278 | Graph knowledge | [Unified project knowledge graph](spec-DEV-278-unified-project-knowledge-graph.md) | DEV-273, DEV-066 |
| 1 | DEV-284 | Scanner | [Safe scanning of untrusted repositories](spec-DEV-284-untrusted-repository-safety.md) | none |
| 2 | DEV-279 | Spec-driven | [Spec-to-code drift gate](spec-DEV-279-spec-code-drift-gate.md) | DEV-278 |
| 2 | DEV-282 | Optimizer | [Measured agentic coding optimizer](spec-DEV-282-measured-context-optimizer.md) | DEV-278 |
| 2 | DEV-283 | Scanner | [Scan any repository into a graph](spec-DEV-283-scan-any-repository.md) | DEV-278, DEV-284 |
| 3 | DEV-280 | Project management | [Agentic project manager](spec-DEV-280-agentic-project-manager.md) | DEV-278, DEV-279 |
| 4 | DEV-281 | Project management | [Agent run orchestration](spec-DEV-281-agent-run-orchestration.md) | DEV-278, DEV-280, DEV-282 |
| 4 | DEV-285 | Scanner | [Scan fleet and continuous rescan](spec-DEV-285-scan-fleet-and-continuous-rescan.md) | DEV-283, DEV-284 |

Why this order: the unified graph (DEV-278) is the shared base for all four pillars. Scanner safety (DEV-284) lands first so no scan feature ships without it. Orchestration and fleet scanning come last because they need the earlier trust gates and measurements.

## 3. Epic acceptance

- **AC-01**: The five end-state questions in `tests/test_project_graph.py` are answered with citations (DEV-278).
- **AC-02**: `agtoosa review --strict` blocks unowned changes and lost proof (DEV-279).
- **AC-03**: The plan reconciles from repository events and no binding action runs without a human decision (DEV-280, DEV-281).
- **AC-04**: A reproducible benchmark reports context savings and success (DEV-282).
- **AC-05**: `agtoosa scan` leaves the target byte-identical, redacts secrets and survives hostile fixtures (DEV-283, DEV-284).
- **AC-06**: A fleet scan with baseline diff works across at least two repositories (DEV-285).

## 4. Non-goals

- No hosted service, account system or multi-tenant server. Scans and runs stay local-first.
- No autonomous merge, release, tag or publish. Those stay with people.
- No new runtime dependency in the core; optional integrations stay optional.
- No parity or superiority claim over other tools without the measured evidence of DEV-282 and the evidence ledger.
