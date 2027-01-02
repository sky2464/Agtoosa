# DEV-431: Show failed checks and unfinished releases after shipping

> **Cycle:** DEV-431  
> **Status:** Build-ready  
> **Target version:** 0.1.11  
> **Change:** feature  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- `/ag-ship` stops once auto-merge is on (DEV-419), so the person has to notice a failed check and ask for the fix.
- PR 367 had a failed Homebrew check for about 43 minutes before the next push.
- Releases are published without the last step: `Formula/agtoosa.rb` and the public Homebrew tap still say 0.1.8, although 0.1.9 and 0.1.10 are out.
- `agtoosa/workflow/repo_upkeep.py` already reads GitHub through a replaceable `gh` runner, which tests can imitate.

### Asked and answered

- **Q1**: Should a story's tasks be built in one pass, or stay one at a time? — **Answer:** Navid asked for a pick after a review of Agtoosa's purpose. The pick was to keep one task at a time and add one command that finishes a task, with the other suggestions left for later. Navid then asked for the spec (2027-01-02).
- **Q2**: What else belongs in this release? — **Answer:** "write spec for next release including the following suggestions on the end", followed by the 0.1.10 ship report (Navid, 2027-01-02). The report ends with: "If a check fails: tell me and I'll fix it on the same branch" and "Once the release is out: run /ag ship --finish v0.1.10". This story makes Agtoosa notice both.

### Decisions

- **Scope**: a read-only `agtoosa ship follow-up` command, run by `/ag` and `/ag-status` when a session starts
- **Excluded**: waiting for or polling CI, fixing or merging by itself, and updating the Homebrew tap from a workflow
- **Constraints**: `agtoosa next` stays offline; the command changes nothing; GitHub access goes only through the person's own `gh` sign-in; answers it cannot read are shown as unknown, never as passed
- **Proof**: tests with recorded `gh` answers for each state
- **Risks**: a slow or missing `gh` must not hold up a session, so each call has a time limit and the command ends with unknown
- **Open**: None.

### Assumptions

- The two closing lines of the ship report are read as features to add, not as steps to run now.

## 1. Goal Contract

- Outcome: The next session says whether the last ship has a failed check or an unfinished release, without waiting on CI
- Success proof: Tests with recorded GitHub answers cover failed, waiting, released, Homebrew behind and unknown

## 2. Acceptance Criteria

- **AC-1**: `agtoosa ship follow-up` reports the current branch's pull request as failed with the names of the failed checks, waiting, merged or none.
- **AC-2**: It compares the version in the project with the latest published release, and reports a version on `main` with no published release as pending or failed, from the release workflow's result.
- **AC-3**: When the project has a `Formula/` file with an older version than the latest release, it reports Homebrew as behind and names `/ag ship --finish vX.Y.Z`.
- **AC-4**: It makes one pass with a time limit on each call and never polls. Without `gh`, a sign-in or a network it says unknown and exits without an error.
- **AC-5**: After a run, `git status` and the files, branches, tags, pull requests and releases are unchanged. `--json` prints the same facts as the text output.
- **AC-6**: `/ag` and `/ag-status` run it once at the start, and mention it only when something failed or is unfinished.

## 3. Tasks

- [x] **Task 1.1**: Do: read the pull request, its checks, the latest release and the formula version through the `gh` runner, and turn them into one list of findings, each with its next step. Change only: `agtoosa/workflow/ship_followup.py`, `tests/test_ship_followup.py`. Leave alone: `agtoosa/workflow/repo_upkeep.py` and every release workflow. Test: recorded answers for failed, waiting, merged, no pull request, release pending, release failed, Homebrew behind, no `gh` and a timeout. Done when: `python -m pytest -q tests/test_ship_followup.py` passes. Criteria: AC-1, AC-2, AC-3, AC-4, AC-5.
- [x] **Task 1.2**: Do: add `agtoosa ship follow-up` with text and `--json` output. Change only: `agtoosa/cli/phase_cmds.py`, `agtoosa/cli/commands/workflow.py`, `tests/test_cli_contracts.py`. Leave alone: the other `ship` actions. Test: both outputs, and that the word is not taken as a story id. Done when: `python -m pytest -q tests/test_cli_contracts.py tests/test_ship_followup.py` passes. Criteria: AC-1, AC-4, AC-5.
- [x] **Task 1.3**: Do: run it once at the start of `/ag` and `/ag-status`, refresh their installed copies and describe it in the release guide. Change only: `agtoosa/workflow/workflow_skills.py`, `docs/releasing.md`, `tests/test_workflow_skills.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.opencode/commands/ag.md`, `.opencode/skills/ag/SKILL.md`, `.windsurf/workflows/ag.md`, `.agents/skills/ag-status/SKILL.md`, `.claude/skills/ag-status/SKILL.md`, `.cursor/commands/ag-status.md`, `.gemini/commands/ag-status.toml`, `.github/prompts/ag-status.prompt.md`, `.opencode/commands/ag-status.md`, `.opencode/skills/ag-status/SKILL.md`, `.windsurf/workflows/ag-status.md`. Leave alone: the rule that `/ag-ship` never waits for CI. Test: both skills name the command once. Done when: `python -m pytest -q tests/test_workflow_skills.py tests/test_ag_next_skill.py tests/test_ag_status_skill.py` passes. Criteria: AC-6.

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| Answers from GitHub | Tampering: a pull request title or check name carries control characters or instructions | Show only names and states, with unprintable characters removed and length limited; never run text from an answer |
| The person's `gh` sign-in | Information disclosure: a token reaches the output | Never read or print the token; pass error text through the existing secret redaction |
| The `gh` command | Elevation of privilege: a read becomes a change | Use fixed read-only arguments and no shell |
| The repository asked about | Spoofing: another remote answers for this project | Let `gh` resolve the repository for this folder and name it in the output |
| A reported finding | Repudiation: not applicable, because the command changes nothing | None needed |
| Slow GitHub answers | Denial of service: a session waits | One pass with a time limit on each call, then report unknown |

## Observability

- The command prints its findings and saves no log. It reports which GitHub read failed, without tokens or personal data.

## 4. Dependencies

- DEV-419 and DEV-420 (shipped in 0.1.9).

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/workflow/ship_phase.py`: `release_decision`, `_stage_release`, `release`
  - Called by: `cmd_ship_phase` in `agtoosa/cli/phase_cmds.py`, `go` in `agtoosa/cli/phase_cmds.py`, `cmd_request_step` in `agtoosa/cli/phase_cmds.py`
  - Tests: `test_the_queue_column_is_filled_and_read` in `tests/test_parallel_lanes.py`, `test_release_blocks_on_critical_readiness_and_says_why` in `tests/test_phase_workflow.py`, `test_release_rolls_back_after_plan_failure` in `tests/test_phase_workflow.py` and 7 more
- `agtoosa/workflow/release_transaction.py`: `shipping`
  - Called by: `close_version` in `agtoosa/workflow/release_plan.py`, `release` in `agtoosa/workflow/ship_phase.py`
  - Tests: none found
- `agtoosa/graph/web/js/session.js`: `checkStudioSession`, `studioFetch`, `takeStudioToken`
  - Called by: `refreshAgents` in `agtoosa/graph/web/js/agents_view.js`, `refreshReview` in `agtoosa/graph/web/js/app.js`, `refreshStudio` in `agtoosa/graph/web/js/home_view.js` and 4 more
  - Tests: none found
- `agtoosa/cli/release_cmd.py`: `cmd_ship_version`, `onboard_versions`, `cmd_release`
  - Called by: `dispatch` in `agtoosa/cli/commands/onboarding.py`, `dispatch` in `agtoosa/cli/commands/workflow.py`, `cmd_init` in `agtoosa/cli/intake_cmd.py` and 1 more
  - Tests: `test_setup_asks_at_a_terminal` in `tests/test_release_plan.py`
- `agtoosa/cli/lifecycle_cmd.py`: `cmd_lifecycle_ship`, `cmd_ci_check`
  - Called by: `dispatch` in `agtoosa/cli/commands/quality.py`, `dispatch` in `agtoosa/cli/commands/workflow.py`
  - Tests: `test_ship_single_story_approved` in `tests/test_spec_cli.py`, `test_ship_release_gate_all` in `tests/test_spec_cli.py`, `test_ship_release_gate_json` in `tests/test_spec_cli.py` and 1 more

## Approval

- 2027-01-02: approved by Navid (spec f13382073d33), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q -n 4 tests/test_ship_followup.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q -n 4 tests/test_cli_contracts.py tests/test_ship_followup.py` passed (exit 0)
- 2027-01-02 Task 1.3: `python -m pytest -q -n 4 tests/test_workflow_skills.py tests/test_ag_next_skill.py tests/test_ag_status_skill.py` passed (exit 0)
