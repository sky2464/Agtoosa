# DEV-412: Complete a requested change in one conversation

> **Cycle:** DEV-412  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The build loop already checks readiness and records task evidence. The entry skill currently separates planning from execution.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

- **Follow-up from the user:** Keep the smart interview during planning and specification even when the request is clear, to protect the project from unwanted drift.
- **Interview length clarification:** One short decision per turn. Use the original request, project knowledge and all previous replies to minimize questions. Do not set a numeric quota or keep asking after progress stops.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Coordinate planning, implementation and verification in one request while keeping the host responsible for editing code.
- Success proof: Drive a temporary project with a scripted editor, repeated steps, failing checks and a signed approval requirement; Simulate adding a search field, a planning-only request and an ambiguous migration across two host formats. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: An isolated edit reaches verified in one request without creating a formal spec or requiring another command. Read-only and plan-only requests never enter editing.
- **AC-2**: Formal work cannot bypass required interviews or approvals. Failed or stalled transitions return a blocker, preserve unfinished state and never auto-publish.
- **AC-3**: One eligible small edit request produces the requested fixture diff and passing evidence, not just a planning document. Existing explicit commands retain their boundaries.
- **AC-4**: Missing decisions produce one focused question. A destructive migration, commit, push, spend, deployment or publication requires scoped authorization before that action.

- **AC-5**: Every full planning route, including plain language, /ag-plan and legacy ag-spec intent, runs the shared interview before writing a spec, plan row, task or implementation. Each turn asks only one short, single-decision question and waits. The next decision uses the original request, current project evidence and all answers, not just the latest reply.
- **AC-6**: Readiness is based on confirmed scope, exclusions, constraints, success evidence and resolution of material risks, never answer totals. A clear full spec still gets a focused scope check unless already confirmed. One reply can finish the interview; a new material gap can extend it beyond former limits. Silence never resolves a blocker. Explicitly accepted assumptions are recorded, not inferred.
- **AC-7**: Before drafting, the host shows the intended outcome, proof, smallest scope, exclusions, constraints and unresolved trade-offs. A later conflicting answer blocks the affected step and reopens only that decision; a changed approved scope requires amendment and reapproval.
- **AC-8**: The host selects only the highest-impact unanswered decision and drops questions resolved incidentally. If another answer would not change the work or its proof, the interview ends without a redundant confirmation. If a required decision remains and progress stalls, the host reports the blocker once and pauses without repeating it, writing the plan or guessing.

## 3. Tasks

- [x] **Task 1.1**: Do: Implement a bounded state transition function from intent through prerequisites, permitted edit, verification and reconciliation. Reuse existing story readiness for formal work and no-story handling for eligible isolated edits. For AC-5 through AC-8 replace MIN_ANSWERS enforcement with a recorded decision-coverage check before mutation and approval. Reject unresolved blockers even with many answers; accept a complete single-answer record. Retain historical approvals, legacy format handling and signature policy. Test a missing answer, an explicit assumption decision, a resumed interview and a changed approved constraint. Change only: `agtoosa/workflow/request_flow.py`, `agtoosa/workflow/build_loop.py`, `tests/test_request_flow.py`, `agtoosa/workflow/spec_quality.py`, `agtoosa/workflow/spec_authoring.py`, `tests/test_spec_gates.py`, `agtoosa/cli/spec_cmd.py`, `tests/test_spec_authoring.py`, `tests/interview_record.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Drive a temporary project with a scripted editor, repeated steps, failing checks and a signed approval requirement. Done when: `python -m pytest -q tests/test_request_flow.py tests/test_spec_gates.py` passes with regression cases for AC-1 and AC-2.

- [x] **Task 2.1**: Do: Expose the next bounded action to the host and refresh managed ag entry templates. Keep explicit planning and build commands intact, and require the host to supply actual edit and verification results. For AC-5 through AC-8 replace all fixed question counts in SMART_INTERVIEW and its template tests with decision-based stopping. Keep full planning interviews, offer optional choices or free text and end the turn after each question. Test branching, early completion and no-progress pause. Change only: `agtoosa/workflow/workflow_skills.py`, `agtoosa/cli/phase_cmds.py`, `agtoosa/cli/commands/workflow.py`, `docs/workflow-commands.md`, `docs/simple-flow.md`, `docs/spec-format-delta.md`, `tests/test_workflow_skills.py`, `.agents/skills/ag-plan/SKILL.md`, `.claude/skills/ag-plan/SKILL.md`, `.cursor/commands/ag-plan.md`, `.gemini/commands/ag-plan.toml`, `.github/prompts/ag-plan.prompt.md`, `.opencode/commands/ag-plan.md`, `.opencode/skills/ag-plan/SKILL.md`, `.windsurf/workflows/ag-plan.md`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.opencode/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.windsurf/workflows/ag.md`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Simulate adding a search field, a planning-only request and an ambiguous migration across two host formats. Done when: `python -m pytest -q tests/test_workflow_skills.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-410
- DEV-411
- DEV-413

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Lifecycle coordinator | 1.1 | none | `agtoosa/workflow/request_flow.py`, `agtoosa/workflow/build_loop.py`, `tests/test_request_flow.py`, `agtoosa/workflow/spec_quality.py`, `agtoosa/workflow/spec_authoring.py`, `tests/test_spec_gates.py`, `agtoosa/cli/spec_cmd.py`, `tests/test_spec_authoring.py`, `tests/interview_record.py` | `python -m pytest -q tests/test_request_flow.py tests/test_spec_gates.py` | builder | standard |
| WP-2 | Host execution loop | 2.1 | WP-1 | `agtoosa/workflow/workflow_skills.py`, `agtoosa/cli/phase_cmds.py`, `agtoosa/cli/commands/workflow.py`, `docs/workflow-commands.md`, `docs/simple-flow.md`, `docs/spec-format-delta.md`, `tests/test_workflow_skills.py`, `.agents/skills/ag-plan/SKILL.md`, `.claude/skills/ag-plan/SKILL.md`, `.cursor/commands/ag-plan.md`, `.gemini/commands/ag-plan.toml`, `.github/prompts/ag-plan.prompt.md`, `.opencode/commands/ag-plan.md`, `.opencode/skills/ag-plan/SKILL.md`, `.windsurf/workflows/ag-plan.md`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.opencode/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.windsurf/workflows/ag.md` | `python -m pytest -q tests/test_workflow_skills.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_request_flow.py tests/test_spec_gates.py`
- `python -m pytest -q tests/test_workflow_skills.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Execution state | Spoofing or tampering: A request expands into unrelated changes or publication. | Restrict each transition to the requested outcome, recheck policy and stop at the first missing permission. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec d8f6059e2a11), recorded by an agent
- 2027-01-01: approved by Perplexity Computer (spec 2f967ed65e4c), recorded by an agent
- 2027-01-01: approved by Perplexity Computer (spec 2a61889c7ba5), recorded by an agent
- 2027-01-01: approved by Navid (spec bcb9fd5695df), recorded by an agent

## Amendments

- 2027-01-01: Preserve the research-first smart interview for all full plans and specs, including clear requests. Check scope drift and exclude required questions from friction penalties. (after approval; needs re-approval)
- 2027-01-01: Use one short question per turn and stop on decision coverage, not question counts. Pause without repetition when blocked. (after approval; needs re-approval)
- 2027-01-01: Build found that the terminal 'spec new' flow must ask for exclusions, constraints and risks, or its specs can no longer be approved. Task 1.1 also changes agtoosa/cli/spec_cmd.py and its test. (after approval; needs re-approval)

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_request_flow.py tests/test_spec_gates.py tests/test_spec_authoring.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_workflow_skills.py tests/test_request_flow.py` passed (exit 0)
