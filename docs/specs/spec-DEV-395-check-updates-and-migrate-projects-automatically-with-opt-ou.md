# DEV-395: Check updates and migrate projects automatically with opt-outs

> **Cycle:** DEV-395  
> **Status:** Build-ready  
> **Target version:** 0.1.1  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The source checkout branch precedes metadata lookup. The CLI wraps update in a command log and the managed /ag entry lacks update routing.

### Asked and answered

- **Q1**: Which scope? **Answer:** A: all four stories in 0.1.1, fixes first.
- **Q2**: Read or convert legacy criteria? **Answer:** A + B, clarified to convert by default with an opt-out and retain native support.
- **Q3**: Explicit or update-time repair? **Answer:** Both, with automatic cleanup unless declined.
- **Q4**: Single confirmation or automatic execution? **Answer:** A with B default: automatic verified non-breaking work, optional combined confirmation.
- **Q5**: Which shorthand should also work? **Answer:** “it should also work with ag”. Cover both terminal `ag` and managed `/ag`.

### Assumptions

- Standalone migration previews until `--apply`. Use disposable fixtures only. Stop on uncertainty before mutation.

## 1. Goal Contract

- Outcome: Route update requests to a checked upgrade with automatic project migration and optional single confirmation.
- Success proof: Exercise mocked release, installer and migration paths with write spies and compare check, default, confirmation and refusal outcomes.

## 2. Acceptance Criteria

- **AC-1**: update --check and upgrade --check report installed/latest versions, breaking status, pending repairs and blockers without wheel downloads, Git pulls, installs, cache, log or workspace writes. Metadata failures return nonzero without writes.
- **AC-2**: Managed `/ag update`, `/ag upgrade`, `/ag update agtoosa` and `/ag update --check` run the corresponding `agtoosa` command without planning a story. “Check for agtoosa updates” is read-only. Forward all supported flags unchanged, never infer consent or breaking acceptance, and preserve bare `/ag` and unrelated requests.
- **AC-3**: Verified non-breaking updates run automatically. --confirm shows versions, conversions, renames, links, hooks and backup location once before writes. Decline or unavailable input cancels without changes. --yes requests unattended mode and conflicts with --confirm. Neither bypasses integrity, conflict checks or --accept-breaking for 0.0.11 to 0.1.0. An unverified install never triggers automatic project edits.
- **AC-4**: Only a verified successful install or already-current tool can repair the identified current project. Outside a project only the tool updates. --no-migrate skips all project writes; --keep-legacy-ids, --skip-case-fix and --keep-legacy-hooks pass through independently. Changed plan scope stops for fresh review. Migration failure restores project state and reports installed version, recovery status and next action separately.
- **AC-5**: In a clean shell with the supported shorthand enabled, `ag update` and `ag upgrade` produce the same actions, output, exit codes and safeguards as `agtoosa`, including `--check`, `--confirm`, `--yes`, `--accept-breaking` and every opt-out. Repeated success produces no further project changes. Never replace another `ag` executable, function or alias; report conflicts and show the full command. Document setup, recovery and both shorthand forms.

## 3. Tasks

- [x] **Task 1.1**: Do: Separate read-only release discovery from installers for source and packaged clients. Change only: `agtoosa/workflow/self_update.py`, `tests/test_update_check.py`, `tests/test_install_source.py`. Leave alone: project state. Test: mocked current, newer, offline and invalid releases with write spies. Done when: `python -m pytest -q tests/test_update_check.py tests/test_install_source.py` passes. Criteria: AC-1.
- [x] **Task 2.1**: Do: Add tool intents before planning in the managed template and synchronize tracked copies. Change only: `agtoosa/workflow/workflow_skills.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `tests/test_workflow_skills.py`, `tests/test_simple_surface.py`. Leave alone: unrelated intents. Test: bare /ag, /ag update, /ag upgrade, natural language, unrelated requests and every flag without implicit consent. Done when: `python -m pytest -q tests/test_workflow_skills.py tests/test_simple_surface.py` passes. Criteria: AC-2.
- [x] **Task 3.1**: Do: Preflight one combined plan and gate installer execution while preserving extras and source protections. Change only: `agtoosa/workflow/self_update.py`, `agtoosa/workflow/update_project.py`, `tests/test_update_project.py`, `tests/test_install_source.py`. Leave alone: breaking policy. Test: decline, no TTY, conflicting flags, checksum and breaking refusals. Done when: `python -m pytest -q tests/test_update_project.py tests/test_install_source.py` passes. Criteria: AC-3.
- [x] **Task 4.1**: Do: Run installed-version migration once without recursive update and revalidate scope. Change only: `agtoosa/workflow/update_project.py`, `agtoosa/workflow/self_update.py`, `tests/test_update_project.py`. Leave alone: other workspaces. Test: failed installation, current tool, changed plan and recovery. Done when: `python -m pytest -q tests/test_update_project.py` passes. Criteria: AC-4.
- [x] **Task 5.1**: Do: Provide a source-tree bin/ag wrapper and collision-aware shell setup for installed users delegating directly to agtoosa; wire aliases and avoid command-log writes on inspection or refusal; document the complete flow. Change only: `bin/ag`, `scripts/ag_shell_alias.sh`, `tests/test_ag_shorthand.py`, `agtoosa/cli/main.py`, `agtoosa/cli/registry.py`, `README.md`, `tests/test_update_cli.py`, `tests/test_verified_cli_c.py`, `tests/test_workflow_skills.py`. Leave alone: release publication. Test: clean and conflicting shells, shorthand parity for all flags and exit statuses, end-to-end fake release and Git project matrix including source checkouts and each opt-out. Done when: `python -m pytest -q tests/test_ag_shorthand.py tests/test_update_cli.py tests/test_verified_cli_c.py tests/test_workflow_skills.py` passes. Criteria: AC-1, AC-2, AC-3, AC-4, AC-5.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Inspect releases | 1.1 | none | `agtoosa/workflow/self_update.py`, `tests/test_update_check.py`, `tests/test_install_source.py` | `python -m pytest -q tests/test_update_check.py tests/test_install_source.py` | none | none |
| WP-2 | Route requests | 2.1 | none | `agtoosa/workflow/workflow_skills.py`, `.agents/skills/ag/SKILL.md`, `.claude/skills/ag/SKILL.md`, `.opencode/skills/ag/SKILL.md`, `tests/test_workflow_skills.py`, `tests/test_simple_surface.py` | `python -m pytest -q tests/test_workflow_skills.py tests/test_simple_surface.py` | none | none |
| WP-3 | Gate consent | 3.1 | WP-1 | `agtoosa/workflow/self_update.py`, `agtoosa/workflow/update_project.py`, `tests/test_update_project.py`, `tests/test_install_source.py` | `python -m pytest -q tests/test_update_project.py tests/test_install_source.py` | none | none |
| WP-4 | Apply after verification | 4.1 | WP-1, WP-3 | `agtoosa/workflow/update_project.py`, `agtoosa/workflow/self_update.py`, `tests/test_update_project.py` | `python -m pytest -q tests/test_update_project.py` | none | none |
| WP-5 | Wire CLI | 5.1 | WP-2, WP-4 | `bin/ag`, `scripts/ag_shell_alias.sh`, `tests/test_ag_shorthand.py`, `agtoosa/cli/main.py`, `agtoosa/cli/registry.py`, `README.md`, `tests/test_update_cli.py`, `tests/test_verified_cli_c.py`, `tests/test_workflow_skills.py` | `python -m pytest -q tests/test_ag_shorthand.py tests/test_update_cli.py tests/test_verified_cli_c.py tests/test_workflow_skills.py` | none | none |

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Inputs | Spoofing, tampering | Verify release origin, digest and installed version. |
| Audit | Repudiation, information disclosure | Report operation IDs and counts, not file contents or secrets. Keep backups private. |
| Execution | Denial of service, elevation of privilege | Bound inputs and never run project-supplied commands during inspection. |

## 4. Dependencies

- After DEV-392, DEV-393 and DEV-394. Only clients containing this feature can provide these defaults.

## Approval

- 2026-12-31: approved by Navid (spec 2c185b831bb9), recorded by an agent
- 2026-12-31: approved by Navid (spec 2956b15706ee), recorded by an agent

## Amendments

- 2026-12-31: Support terminal ag and managed /ag for update, upgrade and checks with identical flags and safeguards; preserve existing ag commands. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_update_check.py tests/test_install_source.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_workflow_skills.py tests/test_simple_surface.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_update_project.py tests/test_install_source.py` passed (exit 0)
- 2026-12-31 Task 4.1: `python -m pytest -q tests/test_update_project.py tests/test_update_cli.py` passed (exit 0)
- 2026-12-31 Task 5.1: `python -m pytest -q tests/test_ag_shorthand.py tests/test_update_cli.py tests/test_verified_cli_c.py tests/test_workflow_skills.py` passed (exit 0)
