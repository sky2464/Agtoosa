# DEV-271: Add acceptance criteria to EPIC-002 so traceability reports full proof

> **Cycle:** DEV-271  
> **Status:** Planned (not built yet; spec approvals are local signed records that CI cannot verify)  
> **Type:** story

---

## Problem Statement

The Studio reports `136 Stories` with `Partial Proof`. `EPIC-002` has no acceptance criteria, so the visualizer rule that requires every story card to have criteria fails and downgrades the whole traceability card. Adding measurable criteria to `EPIC-002` restores the full-mapping state without weakening the visualizer rule.

---

## 1. Goal Contract

- Outcome: EPIC-002 defines numbered acceptance criteria in docs/specs/epic-002-measured-parity-and-knowledge-coverage.md, so agtoosa graph build maps every story to criteria and the Studio traceability card reports 100% mapped with no Partial Proof state.
- Success proof: tests/test_spec_cli.py and a visualizer regression test pass, and the workspace metadata reports all 136 stories with at least one criterion and a non-partial traceability status.

## 2. Acceptance Criteria

- **AC-1**: docs/specs/epic-002-measured-parity-and-knowledge-coverage.md contains at least three AC-n criterion lines, each stating a measurable coverage or parity result for the epic.
- **AC-2**: After agtoosa graph build, the story node for EPIC-002 has at least three criterion child nodes and zero stories from docs/specs contain zero criteria.
- **AC-3**: The Studio workspace metadata computed by agtoosa/graph/visualizer.py reports traceability status AST Verified instead of Partial Proof when every story has at least one criterion.
- **AC-4**: A regression test in tests/test_genesis_onboarding.py reports Partial Proof when one story has zero criteria and reports AST Verified after one criterion is added.

## 3. Tasks

- [x] **Task 1.1**: Add measurable acceptance criteria to docs/specs/epic-002-measured-parity-and-knowledge-coverage.md covering grammar-backed language coverage, gold corpus parity and paired comparison evidence.
- [x] **Task 1.2**: Add a regression test in tests/test_genesis_onboarding.py for the Partial Proof to AST Verified traceability transition.
- [x] **Task 1.3**: Rebuild the graph and confirm EPIC-002 criterion count and workspace traceability status in the delivered section.

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-18: approved by Navid (spec 2d655078811a)

## Evidence

- 2026-12-19 Task 1.1: `.venv/bin/python -m pytest tests/test_spec_cli.py tests/test_parser.py -q` passed (exit 0)
- 2026-12-20 Task 1.2: `python -m pytest tests/test_genesis_onboarding.py -q` passed (exit 0)
- 2026-12-20 Task 1.3: `python -m pytest tests/test_genesis_onboarding.py -q` passed (exit 0)

## Delivered

- After a clean `agtoosa graph build`, `story:EPIC-002` has 3 criterion edges (AC-1 to AC-3 in the epic spec).
- Workspace metadata reports 143 stories, traceability `AST Verified`, "100% Mapped" (checked 2026-12-20).
- `tests/test_genesis_onboarding.py::test_traceability_moves_from_partial_proof_to_ast_verified` covers the transition.
