# DEV-416: Resume interrupted work across assistant sessions

> **Cycle:** DEV-416  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Session handoff already renders project notes. A continuation needs evidence of the current worktree and task, not just the last message.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Restore the correct task and verified checkpoint across sessions without replaying writes or exposing unrelated data.
- Success proof: Interrupt a write and reopen in a second process, another worktree and a malformed legacy fixture; Replay interruptions before and after a write, switch branch, modify a test and resume from another host. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: A second session restores the last complete checkpoint in the same workspace. Corrupt or foreign records cannot select a task automatically.
- **AC-2**: Checkpoint writes remain under ignored local state, reject path escapes and never include secrets, raw prompts or executable instructions.
- **AC-3**: Status is read-only. Continue selects the next unfinished authorized action, not the last completed edit, and invalid evidence triggers verification.
- **AC-4**: An ambiguous branch or unknown remote outcome blocks replay and reports why; no duplicate commit, PR, tag or saved idea is produced.

- **AC-5**: A read-only shipment status request reports queued, failed, published or distribution pending from matching remote evidence; unavailable evidence returns unknown and never starts a shipment.

## 3. Tasks

- [x] **Task 1.1**: Do: Persist a versioned atomic local checkpoint after verified transitions with worktree identity, branch, commit, changed-input fingerprint, task, evidence references and next action. Keep raw conversation out. Change only: `agtoosa/workflow/session_handoff.py`, `agtoosa/workflow/request_checkpoint.py`, `tests/test_session_handoff.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Interrupt a write and reopen in a second process, another worktree and a malformed legacy fixture. Done when: `python -m pytest -q tests/test_session_handoff.py` passes with regression cases for AC-1 and AC-2.

- [x] **Task 2.1**: Do: Resolve continue and status against the live graph, evidence and plan before selecting an action. Reconfirm remote effects from live state; return a choice if multiple candidates conflict. Change only: `agtoosa/workflow/next_router.py`, `agtoosa/workflow/request_flow.py`, `tests/test_resume_flow.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Replay interruptions before and after a write, switch branch, modify a test and resume from another host. Include the AC-5 scenario as a regression fixture. Done when: `python -m pytest -q tests/test_resume_flow.py` passes with regression cases for AC-3 and AC-4, plus AC-5.

## 4. Dependencies

- DEV-412

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Durable checkpoint | 1.1 | none | `agtoosa/workflow/session_handoff.py`, `agtoosa/workflow/request_checkpoint.py`, `tests/test_session_handoff.py` | `python -m pytest -q tests/test_session_handoff.py` | builder | standard |
| WP-2 | Resume reconciliation | 2.1 | WP-1 | `agtoosa/workflow/next_router.py`, `agtoosa/workflow/request_flow.py`, `tests/test_resume_flow.py` | `python -m pytest -q tests/test_resume_flow.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_session_handoff.py`
- `python -m pytest -q tests/test_resume_flow.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Local checkpoint | Spoofing or tampering: Stale session data or a foreign branch causes a repeated write. | Bind minimal records to project, worktree and revision; compare current facts before continuing. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec 931c1e648450), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_session_handoff.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_resume_flow.py` passed (exit 0)
