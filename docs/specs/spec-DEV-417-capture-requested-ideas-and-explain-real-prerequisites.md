# DEV-417: Capture requested ideas and explain real prerequisites

> **Cycle:** DEV-417  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The project manager proposes actions and the plan sync reads story dependencies. A tentative idea must not become an approved story or alter the active queue.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Distinguish saved ideas from approved work and recommend the next unblocked action without hijacking current work.
- Success proof: Contrast brainstorming, save for later, repeated save, rejection, promotion and a concurrent manual plan edit; Exercise scheduling before payments, independent styling, a missing prerequisite and conflicting edges. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: A save request creates one proposed idea without a DEV number, release assignment or active task. A repeated save produces no duplicate.
- **AC-2**: A speculative question or explicit exclusion never writes a proposal. Promotion requires a clear decision and uses the existing planning gates without losing manual notes.
- **AC-3**: A confirmed prerequisite produces a plain explanation and names the next unblocked task. An independent edit is not held behind unrelated backlog work.
- **AC-4**: Speculative edges never block work. Cycles and conflicting priorities return a decision rather than silently rewriting the queue or changing version scope.

- **AC-5**: Deferral records the decision and keeps the active task unchanged. An explicit priority change returns the revised recommendation with the previous decision retained and no new dependency edge.

## 3. Tasks

- [x] **Task 1.1**: Do: Use a dedicated managed ideas section in the project plan, or local notes until a plan exists. Keep stable IDs, normalized duplicates, provenance, deferral and explicit promotion separate from DEV allocation. Change only: `agtoosa/workflow/ideas.py`, `agtoosa/workflow/project_manager.py`, `tests/test_ideas.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Contrast brainstorming, save for later, repeated save, rejection, promotion and a concurrent manual plan edit. Include the AC-5 scenario as a regression fixture. Done when: `python -m pytest -q tests/test_ideas.py` passes with regression cases for AC-1 and AC-2, plus AC-5.

- [x] **Task 2.1**: Do: Wire save-only intent to idea capture without entering editing or delivery. Surface evidence-backed prerequisites and an unblocked next action to the request flow. Distinguish suggestions from confirmed dependencies; preserve the active task unless redirected. Change only: `agtoosa/workflow/request_flow.py`, `agtoosa/workflow/plan_advice.py`, `agtoosa/workflow/plan_sync.py`, `tests/test_idea_advice.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Exercise scheduling before payments, independent styling, a missing prerequisite and conflicting edges. Done when: `python -m pytest -q tests/test_idea_advice.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-412
- DEV-416

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Idea capture | 1.1 | none | `agtoosa/workflow/ideas.py`, `agtoosa/workflow/project_manager.py`, `tests/test_ideas.py` | `python -m pytest -q tests/test_ideas.py` | builder | standard |
| WP-2 | Dependency advice | 2.1 | WP-1 | `agtoosa/workflow/request_flow.py`, `agtoosa/workflow/plan_advice.py`, `agtoosa/workflow/plan_sync.py`, `tests/test_idea_advice.py` | `python -m pytest -q tests/test_idea_advice.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_ideas.py`
- `python -m pytest -q tests/test_idea_advice.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Backlog input | Spoofing or tampering: Casual discussion becomes committed scope. | Persist only an explicit save or clear future-work instruction, using stable identities and a separate proposal state. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec 3ff0ccfdeabe), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_ideas.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_idea_advice.py tests/test_request_flow.py` passed (exit 0)
