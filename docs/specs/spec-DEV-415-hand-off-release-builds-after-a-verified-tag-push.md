# DEV-415: Hand off release builds after a verified tag push

> **Cycle:** DEV-415  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Local alias and post-tag return edits exist. The release job verifies all four platforms, the wheel, source distribution and extension; the public tap remains separate.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: Make both ship spellings return promptly after confirmed automated handoff, with explicit verification and distribution follow-up.
- Success proof: Use fake GitHub results for red or missing checks, duplicate tags, delayed run visibility, draft releases and manual-only projects; Exercise both aliases with a single story, explicit all, unrelated sentences, failed builds and already-updated Homebrew using stubs. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: Only an authorized green merged SHA can be tagged. A failed push or conflicting tag blocks success, and a retry never moves or recreates a tag.
- **AC-2**: An automated handoff returns pending with the tag and Actions destination and performs zero post-push polling by default. Synchronous projects retain their documented release path.
- **AC-3**: Both /ag-ship and /ag ship select the same workflow. Only explicit all selects multiple stories. A phrase about shipping a button never authorizes publishing.
- **AC-4**: Wait reports failure or verifies publication. Finish checks the exact published non-draft tag and assets, resumes only missing authorized guide steps and never retags or duplicates a formula PR.

- **AC-5**: Preflight rejects unrelated staged work, misaligned versions, missing evidence and incomplete versions before tagging. A confirmed handoff returns in under 10 simulated seconds even with a ten-minute runner queue. All four platform binaries, Python packages, VSIX and checksum gates remain mandatory.

## 3. Tasks

- [x] **Task 1.1**: Do: Model verified merge, green exact-commit checks, confirmed tag push, pending publication and manual follow-up as separate outcomes. Make retries reconcile existing remote state instead of writing twice. Change only: `agtoosa/workflow/ship_phase.py`, `tests/test_ship_handoff.py`. Leave alone: live refs, workflows, publication gates and unrelated host files. Test: Use fake GitHub results for red or missing checks, duplicate tags, delayed run visibility, draft releases and manual-only projects. Include the AC-5 scenario as a regression fixture. Done when: `python -m pytest -q tests/test_ship_handoff.py` passes with regression cases for AC-1 and AC-2, plus AC-5.

- [x] **Task 2.1**: Do: Reconcile the existing local edits with handoff decisions, connect the phase adapter and regenerate managed ag and ag-ship copies. Keep --wait and --finish as skill options, not CLI flags. Change only: `agtoosa/workflow/workflow_skills.py`, `agtoosa/cli/phase_cmds.py`, `docs/releasing.md`, `docs/release-planning.md`, `tests/test_workflow_skills.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.opencode/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.windsurf/workflows/ag.md`, `.agents/skills/ag-ship/SKILL.md`, `.claude/skills/ag-ship/SKILL.md`, `.opencode/skills/ag-ship/SKILL.md`, `.cursor/commands/ag-ship.md`, `.opencode/commands/ag-ship.md`, `.gemini/commands/ag-ship.toml`, `.github/prompts/ag-ship.prompt.md`, `.windsurf/workflows/ag-ship.md`. Leave alone: live refs, workflows, publication gates and unrelated host files. Test: Exercise both aliases with a single story, explicit all, unrelated sentences, failed builds and already-updated Homebrew using stubs. Done when: `python -m pytest -q tests/test_workflow_skills.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-414

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Handoff decisions | 1.1 | none | `agtoosa/workflow/ship_phase.py`, `tests/test_ship_handoff.py` | `python -m pytest -q tests/test_ship_handoff.py` | builder | standard |
| WP-2 | Command parity | 2.1 | WP-1 | `agtoosa/workflow/workflow_skills.py`, `agtoosa/cli/phase_cmds.py`, `docs/releasing.md`, `docs/release-planning.md`, `tests/test_workflow_skills.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `.cursor/commands/ag.md`, `.opencode/commands/ag.md`, `.gemini/commands/ag.toml`, `.github/prompts/ag.prompt.md`, `.windsurf/workflows/ag.md`, `.agents/skills/ag-ship/SKILL.md`, `.claude/skills/ag-ship/SKILL.md`, `.opencode/skills/ag-ship/SKILL.md`, `.cursor/commands/ag-ship.md`, `.opencode/commands/ag-ship.md`, `.gemini/commands/ag-ship.toml`, `.github/prompts/ag-ship.prompt.md`, `.windsurf/workflows/ag-ship.md` | `python -m pytest -q tests/test_workflow_skills.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_ship_handoff.py`
- `python -m pytest -q tests/test_workflow_skills.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Release handoff | Spoofing or tampering: An incorrect ref is published or a pending build is called complete. | Match repository, merged commit, tag and run; fail closed on missing evidence and never move a tag. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec e3eb9ae31262), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_ship_handoff.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_workflow_skills.py tests/test_ship_handoff.py` passed (exit 0)
