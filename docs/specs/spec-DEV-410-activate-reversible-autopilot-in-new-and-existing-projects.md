# DEV-410: Activate reversible Autopilot in new and existing projects

> **Cycle:** DEV-410  
> **Status:** Build-ready  
> **Target version:** 0.1.7  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Onboarding already uses setup transactions, installs managed files by target and can initialize a graph. Hosts differ in which instructions they load.

### Asked and answered

- **Q1**: When should Autopilot activate? **Answer:** A. Default on after Agtoosa is enabled for this project, with reversible modes.
- **Q2**: How far should it proceed? **Answer:** A. Smart autonomy for routine requested work; ask about ambiguity, significant trade-offs and consequential actions that lack authorization.

### Assumptions

- **Assumptions accepted by the person:** A
- Scope: v0.1.7, Invisible Engineering. Keep the existing CLI and slash commands, add no mandatory dependency or paid model, and preserve policy and workspace boundaries. Defer Studio redesign, release analytics and full distribution automation.

## 1. Goal Contract

See the [release decisions and user journeys](../architecture/invisible-engineering.md) for cross-story expectations and deferred work.

- Outcome: After project activation, discover existing conventions and fill only missing foundations without overwriting user files.
- Success proof: Exercise clean, existing, repeated and failed setup with custom instructions and policy files; Render instruction-capable and command-only adapters; simulate a partial install and uninstall. Use temporary fixtures and the commands below, not production operations.
- Rollout: exercise enabled and legacy paths before release. Manual mode retains explicit commands. Log only redacted outcome codes and timings, never prompt text or credentials.

## 2. Acceptance Criteria

- **AC-1**: Opening a folder alone never installs anything. Activation defaults to Auto and a second activation produces no duplicate files.
- **AC-2**: Guided shows the decision rationale; Manual and disabled modes never initiate unsolicited work. Switching modes preserves user-owned files and explicit policies.
- **AC-3**: An enabled instruction-capable fixture routes a plain edit without a slash command; unsupported hosts report their fallback and never promise prompt interception.
- **AC-4**: A failed installation restores managed changes; uninstall preserves custom content. No global hook, new paid service or unrelated editor setup is required.

- **AC-5**: New and existing project fixtures show only missing foundations initialized in the selected host. Existing principles outrank inferred conventions and no placeholder planning files are created for an isolated edit.

## 3. Tasks

- [x] **Task 1.1**: Do: Classify empty, existing and managed roots. On deliberate activation persist Auto by default; support Guided, Manual and disable. Discover conventions before filling missing graph and principle context, treating inferred rules as suggestions. Change only: `agtoosa/workflow/onboard.py`, `agtoosa/workflow/autopilot.py`, `tests/test_onboard.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Exercise clean, existing, repeated and failed setup with custom instructions and policy files. Include the AC-5 scenario as a regression fixture. Done when: `python -m pytest -q tests/test_onboard.py` passes with regression cases for AC-1 and AC-2, plus AC-5.

- [x] **Task 2.1**: Do: Expose reversible mode selection in onboarding and emit a minimal managed host instruction to request intent and context before edits. Keep core free of workflow imports. Document each supported target and explicit-command fallback. Change only: `agtoosa/core/agent_rules.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/cli/commands/onboarding.py`, `docs/simple-flow.md`, `tests/test_autopilot_hosts.py`. Leave alone: unrelated workflows, existing user content and release permissions. Test: Render instruction-capable and command-only adapters; simulate a partial install and uninstall. Done when: `python -m pytest -q tests/test_autopilot_hosts.py` passes with regression cases for AC-3 and AC-4.

## 4. Dependencies

- DEV-409

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Discovery and modes | 1.1 | none | `agtoosa/workflow/onboard.py`, `agtoosa/workflow/autopilot.py`, `tests/test_onboard.py` | `python -m pytest -q tests/test_onboard.py` | builder | standard |
| WP-2 | Host bridge | 2.1 | WP-1 | `agtoosa/core/agent_rules.py`, `agtoosa/cli/onboard_cmd.py`, `agtoosa/cli/commands/onboarding.py`, `docs/simple-flow.md`, `tests/test_autopilot_hosts.py` | `python -m pytest -q tests/test_autopilot_hosts.py` | builder | standard |

## Verify

- `python -m pytest -q tests/test_onboard.py`
- `python -m pytest -q tests/test_autopilot_hosts.py`

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Project activation | Spoofing or tampering: A discovered repository triggers unwanted writes. | Require deliberate project enablement; constrain changes to managed sections and a reversible local setting. |
| Local evidence | Repudiation or information disclosure | Keep redacted reason codes and evidence references within the selected workspace. |
| Repeated requests | Denial of service or elevation of privilege | Bound retries, reject out-of-scope writes and never promote inferred intent into permission. |

## Approval

- 2027-01-01: approved by Perplexity Computer (spec 691674c91c97), recorded by an agent

## Evidence

- 2027-01-01 Task 1.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_onboard.py tests/test_offboard.py` passed (exit 0)
- 2027-01-01 Task 2.1: `../Agtoosa/.venv/bin/python -m pytest -q tests/test_autopilot_hosts.py tests/test_agent_rules.py` passed (exit 0)
