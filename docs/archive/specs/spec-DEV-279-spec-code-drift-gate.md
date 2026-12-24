# DEV-279: Spec-driven enforcement: spec-to-code drift gate

> **Cycle:** DEV-279
> **Status:** ✅ Shipped  
> **Type:** story
> **Epic:** [EPIC-004](epic-004-end-state-knowledge-os.md)

---

## Problem Statement

Specs are approved and then drift. Code can change with no spec, and specs can claim criteria that no code or test proves. Traceability reports exist but do not block a merge.

---

## 1. Goal Contract

- Outcome: A change cannot merge when it touches code that no approved spec owns, or when an approved criterion lost its proof.
- Success proof: `agtoosa review --strict` fails on both conditions in `tests/test_spec_drift.py` and passes when specs and proof are in sync.

## 2. Acceptance Criteria

- **AC-1**: Every code unit is mapped to an owning spec through task file lists and `verifies` edges; units with no owner are reported as unspecified, with an allowlist for generated and vendor paths.
- **AC-2**: When code changes, the gate lists the affected specs and criteria, and fails if an approved criterion has no passing proof after the change.
- **AC-3**: `agtoosa spec drift` proposes a spec amendment (new or changed criteria and tasks) for unspecified changes; it never edits an approved spec without the existing approval flow.
- **AC-4**: The CI gate and PR bot comment show the drift summary; a documented override needs a recorded human decision.

## 3. Tasks

- [x] **Task 1.1**: Compute spec ownership and proof coverage from specs, tests and graph edges in `agtoosa/workflow/spec_drift.py` (data passed in; the review engine in `agtoosa/review/intelligence.py` reads the graph edges).
- [x] **Task 1.2**: Extend `agtoosa review --strict` (`agtoosa/cli/lifecycle_cmd.py`, `agtoosa/cli/main.py`) and the CI gate with the drift check and override record (rule `AGT-SPEC_DRIFT`, `agtoosa/workflow/overrides.py`).
- [x] **Task 1.3**: Add `agtoosa spec drift` amendment proposals (`agtoosa/cli/spec_cmd.py`) and the drift summary in the CI and PR bot comments (`agtoosa/review/ci.py`, `agtoosa/review/pr_bot.py`).
- [x] **Task 1.4**: Tests in `tests/test_spec_drift.py`: unowned code, lost proof, allowlist, override, malformed spec.

## 4. Dependencies

DEV-278. Pillar: Pillar 2: spec-driven solution.

## 5. Evidence

- `tests/test_spec_drift.py` covers unowned code, the allowlist, lost and failing proof, an unapproved owner, overrides (active, expired, out of scope), malformed specs, the `review --strict` exit codes, amendment proposals and the PR comment.
- Usage, ownership rules and the override flow: [spec-drift.md](../spec-drift.md).
- The `SPEC_DRIFT` rule is registered in `agtoosa/core/findings.py`.

## Approval

- 2026-12-23: approved by Navid (spec a298b66e622f)
