# DEV-358: Prevent story ID reuse and restore release evidence

> **Cycle:** DEV-358  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- An archive-only identifier was reused in a fixture. The reviewed machine had 24 stale citations across five stories; a clean copy had none.

### Asked and answered

- **Q1**: How should the findings be organized? — **Answer:** A (six focused specifications).
- **Q2**: Which release should include the fixes? — **Answer:** B (critical and high in 0.0.7, medium and low in 0.0.8).

### Assumptions

- Each story targets one release. Independent fixes have separate work packages. A finding already resolved in the integrated tree needs verification, not a second implementation.

## 1. Goal Contract

- Outcome: Maintainers allocate unused story IDs and can trace each refreshed acceptance record to a real rerun.
- Success proof: python -m pytest tests/test_spec_authoring.py tests/test_findings_and_verify.py tests/test_workflow_guides.py -q passes with a regression case per finding and recorded CLI outcomes where applicable.

## 2. Acceptance Criteria

- **AC-1**: F-07: The next ID is above all allocated story IDs in active and archived specs, Master-Plan and local or remote-tracking branch names. Prose-only examples do not reserve IDs. A non-Git folder works and a conflicting existing ID is never overwritten.
- **AC-2**: F-11: The fingerprint gate reports zero mismatches after successful reruns for DEV-273, DEV-274, DEV-318, DEV-319 and DEV-342. Missing local history is reported separately, not counted as remediation.

- **AC-3**: Benchmark discovery reports incompatible signatures as unsupported, measures the allocator against a workspace, and still reports an exception from a compatible target as failed. Strict mode requires valid results.

## 3. Tasks

- [x] **Task 1.1**: Do: Extend the shared allocator for archive-only IDs and integrate DEV-354 branch handling without duplicating it. Test a high example number in narrative prose that must not reserve an ID, differing slugs, branch-only numbers, missing Git and a collision before creation. Restore merged plan records and preserve existing decisions when a linked spec is absent. Change only: `agtoosa/workflow/plan_sync.py`, `docs/Master-Plan.md`, `docs/plan/plan.json`, `tests/test_verified_workflow_g.py`, `agtoosa/workflow/spec_authoring.py`, `tests/test_spec_authoring.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-358 AC-1 in the regression test. Done when: `python -m pytest tests/test_spec_authoring.py -q` passes and the stated outcome is demonstrated (AC-1).
- [x] **Task 1.2**: Do: Inventory current mismatches by story and criterion; review changed tests, rerun their original checks and append evidence only for real successes. Record counts and commands in the runbook. Test stale, empty and failed-run cases in temporary ledgers; require the affected checkout for final proof. Change only: `docs/evidence-recovery.md`, `tests/test_findings_and_verify.py`, `tests/test_workflow_guides.py`. Leave alone: unrelated modules and existing user edits. Test: cite DEV-358 AC-2 in the regression test. Done when: `python -m pytest tests/test_findings_and_verify.py tests/test_workflow_guides.py -q` passes and the stated outcome is demonstrated (AC-2).

- [x] **Task 1.3**: Do: Bind callable signatures before timing and supply an explicit workspace fixture for the read-only allocator. Change only: `agtoosa/benchmark/harness.py`, `agtoosa/workflow/spec_authoring.py`, `tests/test_benchmark.py`. Leave alone: strict thresholds, failure classification and historical baselines. Test: incompatible signature, real measurement and runtime failure. Done when: `python -m pytest tests/test_benchmark.py -q` and the strict benchmark pass (AC-3).

## 4. Dependencies

- Coordinate with DEV-354 AC-1, using its branch discovery where present. Never perform rescue operations, delete ledgers, edit historical hashes or commit machine-local evidence.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | ID reservation | 1.1 | — | `agtoosa/workflow/spec_authoring.py`, `tests/test_spec_authoring.py`, `agtoosa/workflow/plan_sync.py`, `tests/test_verified_workflow_g.py`, `docs/Master-Plan.md`, `docs/plan/plan.json` | `python -m pytest tests/test_spec_authoring.py -q` | builder | standard |
| WP-2 | Evidence recovery | 1.2 | — | `docs/evidence-recovery.md`, `tests/test_findings_and_verify.py`, `tests/test_workflow_guides.py` | `python -m pytest tests/test_findings_and_verify.py tests/test_workflow_guides.py -q` | builder | standard |
| WP-3 | Allocator benchmark | 1.3 | WP-1 | `agtoosa/benchmark/harness.py`, `agtoosa/workflow/spec_authoring.py`, `tests/test_benchmark.py` | `python -m pytest tests/test_benchmark.py -q` | builder | standard |

## 5. Verify

- `python -m pytest tests/test_spec_authoring.py tests/test_findings_and_verify.py tests/test_workflow_guides.py -q`
- `python -m agtoosa review --strict`

## Rollout

- Ship with 0.0.7 only after regression checks pass. Compare with the integrated branch before editing; if already fixed, retain the test and record the passing result instead of duplicating code.
- Use disposable fixtures, respect workspace boundaries and redact diagnostic output. Keep historical records intact. Revert the affected change if existing valid workflows regress.

## Integration notes

- `spec new` calls `next_id`; `_records` in `agtoosa/workflow/launch_readiness.py` displays only the first three issues. Inspect the entire fingerprint gate.

## Approval

- 2026-12-30: approved by Perplexity Computer (spec db59120d5595), recorded by an agent
- 2026-12-30: approved by Perplexity Computer (spec bb04ea3ba0e7), recorded by an agent

## Amendments

- 2026-12-30: Integration: preserve existing queue decisions on partial checkouts, restore the merged plan records, and exercise the allocator with real inputs in strict benchmark CI. (after approval; needs re-approval)

## Evidence

- 2026-12-30 Task 1.1: `python -m pytest tests/test_spec_authoring.py tests/test_verified_workflow_g.py tests/test_plan_sync.py -q` passed (exit 0)
- 2026-12-30 Task 1.2: `python -m pytest tests/test_findings_and_verify.py tests/test_workflow_guides.py -q` passed (exit 0)
- 2026-12-30 Task 1.3: `python -m pytest tests/test_benchmark.py -q` passed (exit 0)
