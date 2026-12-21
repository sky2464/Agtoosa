# DEV-279: Spec-driven enforcement: spec-to-code drift gate

> **Cycle:** DEV-279
> **Status:** Planned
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

- [ ] **Task 1.1**: Compute spec ownership and proof coverage from the graph (pass data in; no GraphStore calls from core helpers).
- [ ] **Task 1.2**: Extend `agtoosa review --strict` and the CI action with the drift check and override record.
- [ ] **Task 1.3**: Add `agtoosa spec drift` amendment proposals and PR bot summary.
- [ ] **Task 1.4**: Tests: unowned code, lost proof, allowlist, override, malformed spec.

## 4. Dependencies

DEV-278. Pillar: Pillar 2: spec-driven solution.

## 5. Evidence

None yet.
