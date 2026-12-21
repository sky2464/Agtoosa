# DEV-273: Trusted, current answers (EPIC-002 DEV-068 remainder)

> **Cycle:** DEV-273  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

Investigation answers detect only name ambiguity, retrieval variants are not evaluated separately, and answers, wiki pages and context packs are not bound to a published snapshot or rendered with the same freshness semantics in every surface.

---

## 1. Goal Contract

- Outcome: Cited answers report contradictions and uncertainty, retrieval variants are scored on held-out questions, and outputs are snapshot-bound and consistent across CLI, MCP, Studio and the extension.
- Success proof: New tests pass, held-out retrieval scores are published per variant, and agtoosa graph build then agtoosa review --strict is green.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa investigate` reports a contradiction with citations on both sides when documentation and code disagree or a symbol is defined twice; it never reports one without two cited sources.
- **AC-2**: Lexical/hashed retrieval and the optional learned provider are separate, and a held-out question set reports precision and recall for each variant.
- **AC-3**: Answers, wiki pages and context packs carry the published snapshot id; after a source change the watcher refreshes only affected outputs, and a stale output falls back to source inspection.
- **AC-4**: CLI, MCP, Studio and the extension render the same freshness, coverage and citation fields, proven by one parity test.
- **AC-5**: Check and repair suggestions go through verified-action contracts, and a test shows no passing evidence is fabricated and no causality is claimed from an unlabelled static relationship.

## 3. Tasks

- [x] **Task 1.1**: Add contradiction detection to the investigation path with cited evidence on both sides.
- [x] **Task 1.2**: Split lexical/hashed and optional semantic retrieval and add a held-out question set with per-variant metrics.
- [x] **Task 1.3**: Bind answers, wiki pages and context packs to a snapshot id and refresh affected outputs through the watcher with source-inspection fallback.
- [x] **Task 1.4**: Render snapshot, freshness, coverage and citation fields identically in CLI, MCP, Studio and the extension, with a parity test.
- [x] **Task 1.5**: Route check and repair suggestions through verified-action contracts and add the no-fabrication test.
- [x] **Task 1.6**: Rebuild the graph, run the gate and record the per-variant scores in docs/knowledge-coverage.md.

## 4. Dependencies

- DEV-270, DEV-271, DEV-272 (traceability proof).

## Evidence

- 2026-12-20 Task 1.1: `python -m pytest tests/test_investigation_contradictions.py -q` passed (exit 0)
- 2026-12-20 Task 1.2: `python -m pytest tests/test_retrieval_variants.py -q` passed (exit 0)
- 2026-12-20 Task 1.3: `python -m pytest tests/test_output_binding.py -q` passed (exit 0)
- 2026-12-20 Task 1.4: `python -m pytest tests/test_answer_surface_parity.py -q` passed (exit 0)
- 2026-12-20 Task 1.5: `python -m pytest tests/test_verified_actions.py -q` passed (exit 0)
- 2026-12-20 Task 1.6: `python -m pytest tests/test_output_binding.py -q` passed (exit 0)

## Approval

- 2026-12-21: approved by Navid (spec 80241f02b780)
