# DEV-355: Trust scenario, proof and capsule verdicts

> **Cycle:** DEV-355  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The local all-skipped report verified successfully. Failed command evidence also passed file comparison, and changing a verification command did not invalidate its capsule.

### Asked and answered

- **Q1**: How should the findings be organized? — **Answer:** A (six focused specifications).
- **Q2**: Which release should include the fixes? — **Answer:** B (critical and high in 0.0.7, medium and low in 0.0.8).

### Assumptions

- Each story targets one release. Independent fixes have separate work packages. A finding already resolved in the integrated tree needs verification, not a second implementation.

## 1. Goal Contract

- Outcome: CLI users can distinguish passing checks from skipped work, failed runs and incomplete returns.
- Success proof: python -m pytest tests/test_capsule_proof_drift.py tests/test_delivery.py tests/test_contracts.py -q passes with a regression case per finding and recorded CLI outcomes where applicable.

## 2. Acceptance Criteria

- **AC-1**: F-01: A corpus with only missing platforms exits 1 on run and verify, a passing plus skipped pair exits 0, and any failure exits 1. JSON and text agree.
- **AC-2**: F-04: A matching citation from an exit-1 run reports integrity true but execution false. Strict verification exits 1 on failed or missing required runs, 0 for complete passing evidence. Default file comparison retains its exit contract.
- **AC-3**: F-06: A return is rejected before acceptance when tasks, owned scope, criteria or verification commands change after pack. A status-only edit still passes.
- **AC-4**: F-09: An interrupted return never publishes an acceptance without its matching result. A retry succeeds, a missing new result fails verification, and legacy imports remain distinguishable.
- **AC-5**: F-10: Default contracts check lists each existing scenario, drift, proof and product-truth artifact once, fails on each malformed fixture and passes when optional files are absent.

## 3. Tasks

- [x] **Task 1.1**: Do: Require at least one actual pass and no failures in both verdicts; test all four combinations and an inconsistent saved flag. Change only: `agtoosa/workflow/scenario_run.py`, `agtoosa/cli/proof_cmds.py`, `tests/test_capsule_proof_drift.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-355 AC-1 in the regression test. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes and the stated outcome is demonstrated (AC-1).
- [x] **Task 1.2**: Do: Expose integrity, execution and criterion coverage separately; label the default verdict as file integrity and add an opt-in strict CLI check. Test changed files and a missing criterion too. Change only: `agtoosa/workflow/proof_graph.py`, `agtoosa/cli/proof_cmds.py`, `agtoosa/cli/main.py`, `docs/delivery.md`, `tests/test_capsule_proof_drift.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-355 AC-2 in the regression test. Done when: `python -m pytest tests/test_capsule_proof_drift.py -q` passes and the stated outcome is demonstrated (AC-2).
- [x] **Task 1.3**: Do: Compare normalized execution requirements to the packed snapshot, retaining explicit file overrides. Require repacking when prior requirements cannot be established; test command-only drift and benign status edits. Change only: `agtoosa/workflow/handoff.py`, `agtoosa/workflow/capsule_export.py`, `tests/test_delivery.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-355 AC-3 in the regression test. Done when: `python -m pytest tests/test_delivery.py -q` passes and the stated outcome is demonstrated (AC-3).
- [x] **Task 1.4**: Do: Publish an immutable result before atomically replacing its referencing receipt. Test failure at each write including replacement of an existing acceptance; preserve legacy records and validate the receipt schema. Change only: `agtoosa/workflow/handoff.py`, `core/contracts/capsule-accepted-v1.schema.json`, `tests/test_delivery.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-355 AC-4 in the regression test. Done when: `python -m pytest tests/test_delivery.py -q` passes and the stated outcome is demonstrated (AC-4).
- [x] **Task 1.5**: Do: Extend discovery only where missing; test two proof stories, absent files and invalid documents against explicit-file mode. Change only: `agtoosa/cli/contracts_cmd.py`, `tests/test_contracts.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-355 AC-5 in the regression test. Done when: `python -m pytest tests/test_contracts.py -q` passes and the stated outcome is demonstrated (AC-5).

## 4. Dependencies

- Compare the selected DEV-336 implementation with f1f75d4 before editing. Keep upstream fixes that pass the cases below. No merge or reset is part of this story.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Scenario verdict | 1.1 | — | `agtoosa/workflow/scenario_run.py`, `agtoosa/cli/proof_cmds.py`, `tests/test_capsule_proof_drift.py` | `python -m pytest tests/test_capsule_proof_drift.py -q` | builder | standard |
| WP-2 | Proof semantics | 1.2 | WP-1 | `agtoosa/workflow/proof_graph.py`, `agtoosa/cli/proof_cmds.py`, `agtoosa/cli/main.py`, `docs/delivery.md`, `tests/test_capsule_proof_drift.py` | `python -m pytest tests/test_capsule_proof_drift.py -q` | builder | standard |
| WP-3 | Spec freshness | 1.3 | — | `agtoosa/workflow/handoff.py`, `agtoosa/workflow/capsule_export.py`, `tests/test_delivery.py` | `python -m pytest tests/test_delivery.py -q` | builder | standard |
| WP-4 | Durable receipt | 1.4 | WP-3 | `agtoosa/workflow/handoff.py`, `core/contracts/capsule-accepted-v1.schema.json`, `tests/test_delivery.py` | `python -m pytest tests/test_delivery.py -q` | builder | standard |
| WP-5 | Contract discovery | 1.5 | — | `agtoosa/cli/contracts_cmd.py`, `tests/test_contracts.py` | `python -m pytest tests/test_contracts.py -q` | builder | standard |

## 5. Verify

- `python -m pytest tests/test_capsule_proof_drift.py tests/test_delivery.py tests/test_contracts.py -q`
- `python -m agtoosa review --strict`

## Rollout

- Ship with 0.0.7 only after regression checks pass. Compare with the integrated branch before editing; if already fixed, retain the test and record the passing result instead of duplicating code.
- Use disposable fixtures, respect workspace boundaries and redact diagnostic output. Keep historical records intact. Revert the affected change if existing valid workflows regress.

## Integration notes

- `agtoosa/cli/proof_cmds.py` dispatches scenario and proof checks. `agtoosa/cli/delivery_cmds.py` handles capsule returns; test both through `tests/test_capsule_proof_drift.py`.

## Approval

- 2026-12-30: approved by Perplexity Computer (spec cc3e4f6a626c), recorded by an agent

## Evidence

- 2026-12-30 Task 1.1: `python -m pytest tests/test_capsule_proof_drift.py -q` passed (exit 0)
- 2026-12-30 Task 1.2: `python -m pytest tests/test_capsule_proof_drift.py -q` passed (exit 0)
- 2026-12-30 Task 1.3: `python -m pytest tests/test_delivery.py -q` passed (exit 0)
- 2026-12-30 Task 1.4: `python -m pytest tests/test_delivery.py -q` passed (exit 0)
- 2026-12-30 Task 1.5: `python -m pytest tests/test_contracts.py -q` passed (exit 0)
