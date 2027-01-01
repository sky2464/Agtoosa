# DEV-413: Refresh changed graph slices and reuse valid verification evidence

> **Cycle:** DEV-413  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The graph has incremental refresh and locking. Test scope already caches successful runs using command and non-documentation file content; environment changes need separate treatment.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Avoid duplicate checks on identical inputs without weakening independent gates or trusting stale graph data.
- Success proof: Compare incremental and clean snapshots for add, rename, delete and a locked database using deterministic time; Vary one field at a time; test mid-run edits, absent Git, malformed records and failed results. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: An unchanged read performs zero rebuilds; one batch produces one refresh and the same affected nodes and edges as a clean build.
- **AC-2**: Lock contention and timeouts return an explicit stale or locked status and never certify graph freshness.
- **AC-3**: Two identical verified local requests run the test command once and report reuse separately. A relevant mutation forces a new run.
- **AC-4**: A failure, skipped check, incomplete identity or edit during execution never creates a valid pass. Local reuse cannot satisfy an independent release gate.

## 3. Tasks

- [x] **Task 1.1**: Do: Coalesce an edit batch into one incremental update, preserving current locking, timeout handling and a bounded rebuild path for unresolved changes. Change only: `agtoosa/workflow/auto_refresh.py`, `tests/test_auto_refresh.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Compare incremental and clean snapshots for add, rename, delete and a locked database using deterministic time. Done when: `python -m pytest -q tests/test_auto_refresh.py` passes with regression cases for AC-1 and AC-2.

- [x] **Task 2.1**: Do: Extend the existing pass record with schema, command, inputs including consumed docs, dependency versions, interpreter, platform, policy and graph relevance. Recheck after execution and write atomically. Change only: `agtoosa/workflow/testing_scope.py`, `tests/test_verification_reuse.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Vary one field at a time; test mid-run edits, absent Git, malformed records and failed results. Done when: `python -m pytest -q tests/test_verification_reuse.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Graph batching | 1.1 | none | `agtoosa/workflow/auto_refresh.py`, `tests/test_auto_refresh.py` | `python -m pytest -q tests/test_auto_refresh.py` | builder | standard |
| WP-2 | Pass reuse | 2.1 | none | `agtoosa/workflow/testing_scope.py`, `tests/test_verification_reuse.py` | `python -m pytest -q tests/test_verification_reuse.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_auto_refresh.py`
- `python -m pytest -q tests/test_verification_reuse.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Local evidence | Spoofing or tampering: A stale snapshot or incompatible pass is reused. | Reject mismatched, incomplete or malformed records and track the exact relevant inputs before and after verification. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec 09034c13f0a0), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_auto_refresh.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_verification_reuse.py tests/test_branch_test_scope.py tests/test_related_tests.py` passed (exit 0)
