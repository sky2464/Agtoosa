# DEV-282: Measured agentic coding optimizer

> **Cycle:** DEV-282
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

Context compilation exists, but there is no measured proof that graph context beats raw file reading for agents, and no feedback on which context actually helped.

---

## 1. Goal Contract

- Outcome: Agents get the smallest context that still solves the task, with measured savings and a learning loop.
- Success proof: `agtoosa benchmark context` reports tokens, cost and task success with and without the graph packet on a pinned task set, and the report is reproducible.

## 2. Acceptance Criteria

- **AC-1**: A pinned task set and harness measure tokens, tool calls, wall time and success with graph context versus raw reading, using recorded agent transcripts or a fake agent offline.
- **AC-2**: Context packets are re-ranked from run feedback (files the agent read after the packet, edits outside the packet) and the change in hit rate is reported.
- **AC-3**: Guard rails run before and after edits: blast-radius preview, strict architecture check, and a suggested test list from `verifies` edges.
- **AC-4**: Claims in docs and the README cite the benchmark output; an unmeasured claim fails the claim ledger check.

## 3. Tasks

- [x] **Task 1.1**: Extend `agtoosa/benchmark/` with the context benchmark and a pinned task set.
- [x] **Task 1.2**: Add the feedback re-ranker to the context compiler (data passed in).
- [x] **Task 1.3**: Add pre- and post-edit guard hooks that call existing review and test selection.
- [x] **Task 1.4**: Wire the claim ledger check and tests.

## 4. Dependencies

DEV-278. Pillar: Pillar 4: agentic coding optimizer.

## 5. Evidence

`agtoosa benchmark context --check-claims` (see [context-benchmark](../context-benchmark.md)); tests in `tests/test_context_bench.py`.

## Approval

- 2026-12-23: approved by Navid (spec c648fb67ecc5)
