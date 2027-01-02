# DEV-418: Benchmark workflow friction and guard against regressions

> **Cycle:** DEV-418  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Existing benchmark infrastructure measures engineering performance. This release needs a matched workflow comparison including user-visible interruption and correctness.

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

- Outcome: Compare the same local tasks with and without orchestration, measuring overhead alongside correctness and authorization.
- Success proof: Use a controlled clock for aggregation and run paired copy, feature, shared contract, migration and recovery scenarios; Cover activation, no-slash edit, explanation, save-only, interrupted resume, critical refusal, release handoff, explicit legacy commands and uninstall. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: Each pair records fixture revision, environment, sample count, prompts, writes, graph refreshes, duplicate checks and separately timed phases. Missing metrics are not reported as zero.
- **AC-2**: A local report shows measured medians against advisory overhead targets below 5, 15 and 30 seconds for Quick, Standard and Advanced. Critical work has no speed shortcut.
- **AC-3**: The default journey completes a routine edit in one prompt with no extra question, formal spec or duplicate identical test. Both paths produce the same intended change and required proof.
- **AC-4**: Regression tests fail for unauthorized effects, lost files, skipped mandatory checks, false success or repeated remote writes. No journey contacts a live provider or relies on wall-clock thresholds.

- **AC-5**: The comparison records time to first useful result, tool calls, added files and user interactions. Token use is measured only when available. A handoff simulation reports terminal wait separately from runner queue and compilation.

- **AC-6**: Both a vague request and a fully specified feature run the full interview in scripted planning journeys. A missing required interview, invented answer, premature write or ignored scope correction fails the benchmark. Necessary questions are reported separately from repeated or irrelevant ones.
- **AC-7**: Scripted journeys show one complete reply ending a clear full-spec interview, divergent replies changing the next question, an answer resolving multiple gaps, and a new material decision beyond eight answers. A compound question, repeated known fact, arbitrary cutoff, extra confirmation or repeated stall fails the benchmark. A blocked case pauses without writing.

## 3. Tasks

- [x] **Task 1.1**: Do: Create a reproducible local runner with identical fixtures and scripted edits for direct and managed paths. Report cold and warm samples, median, p95, time to first result, total time and orchestration excluding edit, required tests and external delay. Change only: `agtoosa/benchmark/workflow_friction.py`, `scripts/benchmark_workflow.py`, `tests/test_workflow_friction.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Use a controlled clock for aggregation and run paired copy, feature, shared contract, migration and recovery scenarios. Include the AC-5 scenario as a regression fixture. Done when: `python -m pytest -q tests/test_workflow_friction.py` passes with regression cases for AC-1 and AC-2, plus AC-5.

- [x] **Task 2.1**: Do: Run scripted host journeys in temporary projects and document reproducible comparison commands, mode rollback, timing limitations and unsupported-host fallback. Compare final effects as well as timings. For AC-6 and AC-7 assert the exact next decision or stop after each scripted reply, including a long case that still has one substantive gap, a single-reply completion and a stalled blocker. Compare two branching answers, clear and vague full specs, accepted assumptions, a changed constraint and an isolated edit. Assert no premature writes and count avoidable interruptions separately. Change only: `tests/test_autopilot_journeys.py`, `docs/autopilot-validation.md`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Cover activation, no-slash edit, explanation, save-only, interrupted resume, critical refusal, release handoff, explicit legacy commands and uninstall. Done when: `python -m pytest -q tests/test_autopilot_journeys.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-415
- DEV-416
- DEV-417

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Paired measurements | 1.1 | none | `agtoosa/benchmark/workflow_friction.py`, `scripts/benchmark_workflow.py`, `tests/test_workflow_friction.py` | `python -m pytest -q tests/test_workflow_friction.py` | tester | standard |
| WP-2 | End-to-end gates | 2.1 | WP-1 | `tests/test_autopilot_journeys.py`, `docs/autopilot-validation.md` | `python -m pytest -q tests/test_autopilot_journeys.py` | tester | standard |

## Verify

- `python -m pytest -q tests/test_workflow_friction.py`
- `python -m pytest -q tests/test_autopilot_journeys.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Benchmark fixtures | Spoofing or tampering: Measurements reward skipped work or trigger live operations. | Use isolated synthetic workspaces, stub all remote effects and fail correctness checks before comparing timings. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec f209c71f8469), recorded by an agent
- 2027-01-01: approved by Perplexity Computer (spec c4e20a85c6ab), recorded by an agent
- 2027-01-01: approved by Perplexity Computer (spec 48dfb315e0c1), recorded by an agent

## Amendments

- 2027-01-01: Preserve the research-first smart interview for all full plans and specs, including clear requests. Check scope drift and exclude required questions from friction penalties. (after approval; needs re-approval)
- 2027-01-01: Use one short question per turn and stop on decision coverage, not question counts. Pause without repetition when blocked. (after approval; needs re-approval)

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_workflow_friction.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_autopilot_journeys.py` passed (exit 0)
