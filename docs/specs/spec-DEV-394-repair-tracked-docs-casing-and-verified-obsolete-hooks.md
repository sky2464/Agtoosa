# DEV-394: Repair tracked docs casing and verified obsolete hooks

> **Cycle:** DEV-394  
> **Status:** Build-ready  
> **Target version:** 0.1.1  
> **Change:** feature  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Doctor reads Git path casing and matches legacy command fragments. A filename alone cannot establish equivalent guard coverage.

### Asked and answered

- **Q1**: Which scope? **Answer:** A: all four stories in 0.1.1, fixes first.
- **Q2**: Read or convert legacy criteria? **Answer:** A + B, clarified to convert by default with an opt-out and retain native support.
- **Q3**: Explicit or update-time repair? **Answer:** Both, with automatic cleanup unless declined.
- **Q4**: Single confirmation or automatic execution? **Answer:** A with B default: automatic verified non-breaking work, optional combined confirmation.

### Assumptions

- Standalone migration previews until `--apply`. Use disposable fixtures only. Stop on uncertainty before mutation.

## 1. Goal Contract

- Outcome: Diagnose and repair case-sensitive documentation paths and proven obsolete hooks without discarding custom behavior.
- Success proof: Compare Git index, links and hook settings across preview, apply, repeat and revert on temporary projects.

## 2. Acceptance Criteria

- **AC-1**: The default plan uses temporary two-step Git renames for Docs/ and Docs/Context/ on both filesystem types. It updates resolvable relative links, preserving fragments, examples and external URLs. Ambiguous links, case collisions or occupied intermediate names block writes.
- **AC-2**: Only an unmodified known hook with equivalent active guard coverage by event and matcher can be removed or replaced. Replacement must be active before removal. Custom or unknown hooks, malformed settings and uncertain coverage require manual review and block automatic repair. Unrelated settings and ordering survive.
- **AC-3**: Read-only doctor reports exact tracked path mismatches, link risks and each legacy hook as verified redundant, replacement required or manual review with reason and proposed action.
- **AC-4**: Preview lists paths, links and hook actions. --skip-case-fix and --keep-legacy-hooks suppress only their respective repairs and dependent edits. A second apply is empty. Failure and revert restore tracked names, links, index and settings exactly.

## 3. Tasks

- [x] **Task 1.1**: Do: Plan tracked renames and link edits against final paths. Change only: `agtoosa/workflow/project_layout.py`, `agtoosa/workflow/case_repair.py`, `tests/test_case_repair.py`, `tests/test_existing_project_results.py`. Leave alone: external targets. Test: nested renames, collisions and fragments on macOS and Linux. Done when: `python -m pytest -q tests/test_case_repair.py tests/test_existing_project_results.py` passes. Criteria: AC-1.
- [x] **Task 2.1**: Do: Classify full hook identity and plan guarded replacements without running legacy scripts. Change only: `agtoosa/workflow/hook_guard.py`, `agtoosa/workflow/hook_repair.py`, `tests/test_hook_repair.py`. Leave alone: custom commands. Test: synthetic stdin fixtures for eight reported guard cases, missing guard and custom matchers. Done when: `python -m pytest -q tests/test_hook_repair.py` passes. Criteria: AC-2.
- [x] **Task 3.1**: Do: Expose both planners through doctor with redacted diagnostics. Change only: `agtoosa/workflow/doctor.py`, `tests/test_existing_project_results.py`, `tests/test_repair_diagnostics.py`. Leave alone: project state. Test: mixed, clean and malformed fixtures. Done when: `python -m pytest -q tests/test_existing_project_results.py tests/test_repair_diagnostics.py` passes. Criteria: AC-3.
- [x] **Task 4.1**: Do: Join both repair plans to the shared journal and document CLI opt-outs. Change only: `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/commands/onboarding.py`, `agtoosa/cli/platform_cmds.py`, `README.md`, `tests/test_repair_migration.py`, `tests/test_platform_tools.py`. Leave alone: unrelated Git state. Test: combined conversion, each opt-out, interrupted apply and revert. Done when: `python -m pytest -q tests/test_repair_migration.py tests/test_platform_tools.py` passes. Criteria: AC-1, AC-2, AC-3, AC-4.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Normalize paths | 1.1 | none | `agtoosa/workflow/project_layout.py`, `agtoosa/workflow/case_repair.py`, `tests/test_case_repair.py`, `tests/test_existing_project_results.py` | `python -m pytest -q tests/test_case_repair.py tests/test_existing_project_results.py` | none | none |
| WP-2 | Verify hooks | 2.1 | none | `agtoosa/workflow/hook_guard.py`, `agtoosa/workflow/hook_repair.py`, `tests/test_hook_repair.py` | `python -m pytest -q tests/test_hook_repair.py` | none | none |
| WP-3 | Diagnose | 3.1 | WP-1, WP-2 | `agtoosa/workflow/doctor.py`, `tests/test_existing_project_results.py`, `tests/test_repair_diagnostics.py` | `python -m pytest -q tests/test_existing_project_results.py tests/test_repair_diagnostics.py` | none | none |
| WP-4 | Apply repairs | 4.1 | WP-3 | `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/commands/onboarding.py`, `agtoosa/cli/platform_cmds.py`, `README.md`, `tests/test_repair_migration.py`, `tests/test_platform_tools.py` | `python -m pytest -q tests/test_repair_migration.py tests/test_platform_tools.py` | none | none |

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Inputs | Spoofing, tampering | Verify hook identity and reject conflicting Git paths. |
| Audit | Repudiation, information disclosure | Report operation IDs and counts, not file contents or secrets. Keep backups private. |
| Execution | Denial of service, elevation of privilege | Bound inputs and never run project-supplied commands during inspection. |

## 4. Dependencies

- After DEV-392 and DEV-393 for shared migration wiring. Do not execute discovered hooks.

## Approval

- 2026-12-31: approved by Navid (spec 8502ac80720d), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_case_repair.py tests/test_existing_project_results.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_hook_repair.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_existing_project_results.py tests/test_repair_diagnostics.py` passed (exit 0)
- 2026-12-31 Task 4.1: `python -m pytest -q tests/test_repair_migration.py tests/test_platform_tools.py` passed (exit 0)
