# DEV-411: Select a risk-based fast path for each change

> **Cycle:** DEV-411  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Test scope already classifies paths and chooses graph-linked tests. The routing decision must also account for confidence and critical boundaries.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

- **Follow-up from the user:** Keep the smart interview during planning and specification even when the request is clear, to protect the project from unwanted drift.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Choose the smallest safe workflow from graph coverage, user intent and project rules, explaining escalation.
- Success proof: Use a label edit, isolated feature, shared interface, schema migration and one-line permission change; Compare scoped and fallback selections for empty mappings, broader edits and mandatory checks. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: An isolated label edit with proven coverage returns Quick, a local feature Standard, a shared contract Advanced and permission changes Critical.
- **AC-2**: Missing or stale impact evidence blocks Quick. Policy can raise but never lower the required minimum.
- **AC-3**: The selected plan lists affected tests and a reason for each fallback; zero linked tests never counts as a pass.
- **AC-4**: Expansion into sensitive files reruns classification before completion and cannot remove independent CI, architecture or authorization gates.

- **AC-5**: A clear or detailed prompt never downgrades a full plan or spec to a small task. Explicit planning, unresolved constraints or conflicting project principles block direct editing until the relevant scope decision is resolved.

## 3. Tasks

- [x] **Task 1.1**: Do: Map intent, change type, affected consumers, graph completeness, reversibility and policy to Quick, Standard, Advanced or Critical with reason codes and mandatory checks. Classify planning intent and policy requirements before scoring complexity. Compare a precise migration request with a bounded copy edit for AC-5. Change only: `agtoosa/workflow/change_risk.py`, `tests/test_change_risk.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Use a label edit, isolated feature, shared interface, schema migration and one-line permission change. Done when: `python -m pytest -q tests/test_change_risk.py` passes with regression cases for AC-1 and AC-2.

- [x] **Task 2.1**: Do: Connect risk to scoped verification, expanding after newly discovered paths and retaining critical guards. Distinguish missing coverage from a pass. Change only: `agtoosa/workflow/testing_scope.py`, `agtoosa/workflow/related_tests.py`, `tests/test_branch_test_scope.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Compare scoped and fallback selections for empty mappings, broader edits and mandatory checks. Done when: `python -m pytest -q tests/test_branch_test_scope.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-409
- DEV-413

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Risk decision | 1.1 | none | `agtoosa/workflow/change_risk.py`, `tests/test_change_risk.py` | `python -m pytest -q tests/test_change_risk.py` | builder | standard |
| WP-2 | Scope enforcement | 2.1 | WP-1 | `agtoosa/workflow/testing_scope.py`, `agtoosa/workflow/related_tests.py`, `tests/test_branch_test_scope.py` | `python -m pytest -q tests/test_branch_test_scope.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_change_risk.py`
- `python -m pytest -q tests/test_branch_test_scope.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Risk classification | Spoofing or tampering: A narrow diff hides a sensitive change. | Take the highest evidenced risk and enforce policy floors even when graph coverage is missing. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec ac0b5cd9dc0d), recorded by an agent
- 2027-01-01: approved by Perplexity Computer (spec 02f06567dbf9), recorded by an agent

## Amendments

- 2027-01-01: Preserve the research-first smart interview for all full plans and specs, including clear requests. Check scope drift and exclude required questions from friction penalties. (after approval; needs re-approval)

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_change_risk.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_branch_test_scope.py tests/test_related_tests.py` passed (exit 0)
