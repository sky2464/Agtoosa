# DEV-414: Report outcomes quietly with optional engineering detail

> **Cycle:** DEV-414  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Index progress has separate terminal and plain rendering. The assistant also needs an outcome contract distinct from tool output.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Replace routine process narration with accurate plain-language progress, exceptions and proof on demand.
- Success proof: Capture terminal, non-terminal and JSON outputs for success, reused, skipped, stale, failed and queued results; Snapshot beginner, Guided and detail-on-request responses, including a blocked permission and queued release. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: Routine successful edits show at most three visible stages. JSON remains parseable without progress text and non-terminal output contains no control codes.
- **AC-2**: Reused, skipped, failed and pending states are distinguishable; redacted detail includes reasons and commands without private inputs.
- **AC-3**: A routine edit reports what changed and what was checked without listing internal commands, story administration or unexplained jargon.
- **AC-4**: A blocker shows the next user decision without waiting for a detail request. Pending publication is never described as delivered.

## 3. Tasks

- [x] **Task 1.1**: Do: Render a short outcome, evidence summary and outstanding decision from structured events. Coalesce routine progress and provide optional detail without changing machine-readable output. Change only: `agtoosa/cli/progress.py`, `tests/test_index_progress.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Capture terminal, non-terminal and JSON outputs for success, reused, skipped, stale, failed and queued results. Done when: `python -m pytest -q tests/test_index_progress.py` passes with regression cases for AC-1 and AC-2.

- [x] **Task 2.1**: Do: Teach managed entry instructions to summarize results, show actionable blockers immediately and explain engineering detail on request or in Guided mode. Change only: `agtoosa/workflow/workflow_skills.py`, `docs/simple-flow.md`, `tests/test_quiet_workflow.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.opencode/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.windsurf/workflows/ag.md`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Snapshot beginner, Guided and detail-on-request responses, including a blocked permission and queued release. Done when: `python -m pytest -q tests/test_quiet_workflow.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-412

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Outcome renderer | 1.1 | none | `agtoosa/cli/progress.py`, `tests/test_index_progress.py` | `python -m pytest -q tests/test_index_progress.py` | builder | standard |
| WP-2 | Conversation policy | 2.1 | WP-1 | `agtoosa/workflow/workflow_skills.py`, `docs/simple-flow.md`, `tests/test_quiet_workflow.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.opencode/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.windsurf/workflows/ag.md` | `python -m pytest -q tests/test_quiet_workflow.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_index_progress.py`
- `python -m pytest -q tests/test_quiet_workflow.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| User-facing diagnostics | Spoofing or tampering: A terse response hides failed checks or exposes sensitive detail. | Preserve failure and omission labels, redact before rendering and isolate machine output. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec 4249b9cdc4ea), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_index_progress.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_quiet_workflow.py tests/test_workflow_skills.py` passed (exit 0)
