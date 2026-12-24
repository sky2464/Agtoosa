# DEV-276: Gold corpora with development and held-out partitions (EPIC-002 DEV-064 remainder)

> **Cycle:** DEV-276  
> **Status:** ✅ Shipped  
> **Type:** story

---

## Problem Statement

The graph-quality evaluator scores all eleven current language families, but each family has one tiny fixture and no development/held-out split. Metrics from a single small fixture cannot support an all-language accuracy claim, and tuning against the same fixtures that are scored hides overfitting. This is the remaining open box of DEV-064 in EPIC-002 (#87, umbrellas #20 and #32).

---

## 1. Goal Contract

- Outcome: Every current family has independently labelled development and held-out corpora with ambiguity and negative cases, and every reported metric states raw counts and its scored universe.
- Success proof: `python scripts/evaluate_graph_quality.py` reports per-family development and held-out metrics with true-positive, false-positive and false-negative counts and declared denominators, and the evaluator tests pass.

## 2. Acceptance Criteria

- **AC-1**: `tests/fixtures/trusted_graph/gold.json` declares, for each of the eleven current families (python, ts_js, go, java, rust, csharp, cpp, shell, sql, prisma, dockerfile), a `dev` and a `heldout` partition, each with its own root, labelled nodes, directed typed edges, negative nodes and ambiguity cases.
- **AC-2**: The held-out partition is never read by tuning code paths; a test fails if held-out file paths appear in any parser or resolver fixture list outside the evaluator.
- **AC-3**: Output reports per family and per partition: node and edge true-positive, false-positive and false-negative counts, precision, recall, the declared denominators and a list of unsupported cases. A family with a missing partition makes the full-scope gate fail.
- **AC-4**: Each family has at least one ambiguity fixture and one negative (ghost-symbol) fixture per partition, and a wrong concrete resolution on any ambiguity fixture fails the gate.
- **AC-5**: Smoke-suite results stay labelled with their limited scope and are never merged into the full-scope numbers.
- **AC-6**: Existing mutation tests still pass, plus a new one proving that moving a label from held-out to dev changes the published partition counts.

## 3. Tasks

- [x] **Task 1.1**: Extend the gold schema and validator with `dev` and `heldout` partitions; reject manifests that omit either for any family.
- [x] **Task 1.2**: Author independent dev and held-out corpora for python, ts_js and shell with ambiguity and negative cases.
- [x] **Task 1.3**: Author dev and held-out corpora for go, java, rust, csharp and cpp.
- [x] **Task 1.4**: Author dev and held-out corpora for sql, prisma and dockerfile.
- [x] **Task 1.5**: Report per-partition counts, denominators and unsupported cases; add the held-out isolation test and the partition mutation test.
- [x] **Task 1.6**: Update the claim ledger and docs, and tick the open DEV-064 box in EPIC-002.

## 4. Dependencies

- Independent of DEV-065 (grammar adapters) and DEV-067. Feeds DEV-275 paired evaluation, which needs frozen corpora.

## 5. Notes

- Labels must be written from the fixture source by hand, not generated from parser output, so the corpus stays independent of the system under test.
- Keep the evaluator offline and dependency-free.
- Delivered layout: the new corpora live in `tests/fixtures/gold_corpora/{dev,heldout}`, each with its own `gold.json`, instead of extra partitions inside `trusted_graph/gold.json`. The existing `trusted_graph` and `heldout_graph` fixtures are the frozen smoke suites that `docs/evidence/cohort-freeze.json` hashes, so changing them would invalidate the recorded paired runs.

## Approval

- 2026-12-23: approved by Navid (spec 5335ebd476c4)
