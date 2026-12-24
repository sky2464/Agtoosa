# DEV-275: Pinned paired evaluation and release evidence ledger (EPIC-002 DEV-069 plan)

> **Cycle:** DEV-275  
> **Status:** Done (retrieval, answer and citation comparison skipped by the owner; no parity claim)  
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
- **AC-2**: Paired node and edge evaluations are run, then cold and warm index, update and query latency, memory, model tokens and cost, with raw samples published. Retrieval, answer and citation comparisons were skipped by the owner, the recorded runs say so, and no parity is claimed from them.
- **AC-3**: Stale-patch refusal, reindex-after-repair, required project checks and rollback reconciliation are re-verified against the new foundation, and regressions are filed on their owning stories.
- **AC-4**: Core and optional install suites, docs and architecture checks pass; a release version is assigned only after evidence review.

## 3. Tasks

- [x] **Task 1.1**: Freeze the cohort: commits, profiles, corpus hashes, configuration, hardware and budgets.
- [x] **Task 1.2**: Run paired accuracy and retrieval evaluations and publish raw samples. _Node and edge runs are recorded. Retrieval, answer and citation runs were skipped by owner decision on 2026-12-20 (accepted, no parity claim)._
- [x] **Task 1.3**: Run latency, memory, token and cost measurements.
- [x] **Task 1.4**: Re-verify repair and rollback behaviour and file any regressions.
- [x] **Task 1.5**: Run the install suites and checks, then write the release evidence ledger.

## 4. Dependencies

- DEV-273, DEV-274; owner provides hardware freeze.

## Amendments

- 2026-12-24: AC-2 now says that the retrieval, answer and citation comparisons were skipped, as the owner decided on 2026-12-20. Chosen by Navid on a decision card; this wording needs a signed approval.

## Offline delivery and owner steps

Done here: `agtoosa/workflow/evidence_cohort.py` and `scripts/paired_eval.py` (freeze, raw-sample measurement, release ledger), tests, and Task 1.4 (stale-patch refusal, reindex-after-repair, required project check and rollback now covered by tests in `tests/test_repair_verification.py`; no regressions found).

The owner steps for Tasks 1.1 to 1.3 and 1.5, run on the frozen machine and recorded in `docs/evidence/`:
1. `python scripts/paired_eval.py freeze --reference-commit 1cd9a36c0c57a661d2d2234bc3207e887e1ba104` records commits, profiles, corpus hashes, hardware and budgets in `docs/evidence/cohort-freeze.json`.
2. `python scripts/paired_eval.py measure` writes Agtoosa raw samples to `docs/evidence/raw/`.
3. Install the pinned reference commit, convert its output with a committed adapter, and add a valid record to `docs/evidence/paired-runs.json`.
4. Run the core and optional install suites and write `docs/evidence/install-checks.json` as `{"core": true, "optional": true, "architecture": true}`.
5. `python scripts/paired_eval.py ledger` exits 0 only when a version may be assigned.
