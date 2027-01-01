# DEV-409: Route ordinary project requests without slash commands

> **Cycle:** DEV-409  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The current skill router scores trigger words. A hit on “ship” alone cannot distinguish a question from permission to publish.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Understand requests without slash commands while keeping questions read-only and consequential actions explicitly authorized.
- Success proof: Contrast ‘add payments’, ‘save payments for later’, ‘how hard is it?’, ‘do not build’ and quoted release instructions; Compare old route fields and new effect limits on explicit commands, conflicting requests and empty input. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: A clear edit returns an edit intent; save-only returns a proposal without implementation.
- **AC-2**: Questions, brainstorming, negation and quoted commands never grant write or release permission; unclear targets return one clarification.
- **AC-3**: Existing explicit commands and aliases resolve to their prior skills and disabled skills remain unavailable.
- **AC-4**: The router returns a bounded structured decision without changing files, invoking a model or contacting a service. A skill match alone cannot authorize an effect.

- **AC-5**: A request for current release status returns a read-only intent; a clear instruction to save work for later cannot initiate an edit to product code. Explicit stop wins over any pending action.

## 3. Tasks

- [x] **Task 1.1**: Do: Define a deterministic host intent record with kind, target, allowed effects, reason and uncertainty. Separate an idea, an explicit save, a plan, an edit, a status request, resume and shipping. Change only: `agtoosa/workflow/intent.py`, `tests/test_intent.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Contrast ‘add payments’, ‘save payments for later’, ‘how hard is it?’, ‘do not build’ and quoted release instructions. Include the AC-5 scenario as a regression fixture. Done when: `python -m pytest -q tests/test_intent.py` passes with regression cases for AC-1 and AC-2, plus AC-5.

- [x] **Task 2.1**: Do: Expose the intent decision alongside existing route results for host consumers; resolve explicit commands first, preserving catalog overrides, disabled entries and legacy aliases. Change only: `agtoosa/workflow/skill_router.py`, `agtoosa/cli/hygiene_cmds.py`, `tests/test_skill_router.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Compare old route fields and new effect limits on explicit commands, conflicting requests and empty input. Done when: `python -m pytest -q tests/test_skill_router.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- None recorded.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Intent contract | 1.1 | none | `agtoosa/workflow/intent.py`, `tests/test_intent.py` | `python -m pytest -q tests/test_intent.py` | builder | standard |
| WP-2 | Router integration | 2.1 | WP-1 | `agtoosa/workflow/skill_router.py`, `agtoosa/cli/hygiene_cmds.py`, `tests/test_skill_router.py` | `python -m pytest -q tests/test_skill_router.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_intent.py`
- `python -m pytest -q tests/test_skill_router.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Host input | Spoofing or tampering: Quoted or negated text is mistaken for a command. | Require a scoped affirmative request and preserve an explicit read-only veto. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec e96063313e74), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_intent.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_skill_router.py` passed (exit 0)
