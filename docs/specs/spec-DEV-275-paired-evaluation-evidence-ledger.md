# DEV-275: Pinned paired evaluation and release evidence ledger (EPIC-002 DEV-069 plan)

> **Cycle:** DEV-275  
> **Status:** Planned  
> **Type:** story

---

## Problem Statement

No paired comparison runs exist, so parity claims have no frozen, reproducible evidence. This story is planned last because it needs frozen corpora and hardware, and it must not start before DEV-273 and DEV-274 land.

---

## 1. Goal Contract

- Outcome: A pinned, reproducible paired evaluation with raw samples and a release evidence ledger that a release version can cite.
- Success proof: The ledger lists frozen commits, install profiles, corpus hashes, configuration and hardware, with raw samples published and workload limits stated.

## 2. Acceptance Criteria

- **AC-1**: The ledger freezes the commits, install profiles, corpus hashes, ignore rules, model/provider configuration, hardware and budgets before any run.
- **AC-2**: Paired node, edge, retrieval, answer and citation evaluations are run, then cold and warm index, update and query latency, memory, context tokens and cost, with raw samples published.
- **AC-3**: Stale-patch refusal, reindex-after-repair, required project checks and rollback reconciliation are re-verified against the new foundation, and regressions are filed on their owning stories.
- **AC-4**: Core and optional install suites, docs and architecture checks pass; a release version is assigned only after evidence review.

## 3. Tasks

- [ ] **Task 1.1**: Freeze the cohort: commits, profiles, corpus hashes, configuration, hardware and budgets.
- [ ] **Task 1.2**: Run paired accuracy and retrieval evaluations and publish raw samples.
- [ ] **Task 1.3**: Run latency, memory, token and cost measurements.
- [ ] **Task 1.4**: Re-verify repair and rollback behaviour and file any regressions.
- [ ] **Task 1.5**: Run the install suites and checks, then write the release evidence ledger.

## 4. Dependencies

- DEV-273, DEV-274; owner provides hardware freeze.
