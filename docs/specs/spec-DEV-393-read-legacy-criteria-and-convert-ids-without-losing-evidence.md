# DEV-393: Read legacy criteria and convert IDs without losing evidence

> **Cycle:** DEV-393  
> **Status:** Build-ready  
> **Target version:** 0.1.1  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The graph reader accepts some AC tables but the workflow expects bullets. The supplied DreamToosa story 005a example contains TRI-A-001 rows and four open gates.

### Asked and answered

- **Q1**: Which scope? **Answer:** A: all four stories in 0.1.1, fixes first.
- **Q2**: Read or convert legacy criteria? **Answer:** A + B, clarified to convert by default with an opt-out and retain native support.
- **Q3**: Explicit or update-time repair? **Answer:** Both, with automatic cleanup unless declined.
- **Q4**: Single confirmation or automatic execution? **Answer:** A with B default: automatic verified non-breaking work, optional combined confirmation.

### Assumptions

- Standalone migration previews until `--apply`. Use disposable fixtures only. Stop on uncertainty before mutation.

## 1. Goal Contract

- Outcome: Recognize legacy criteria across the lifecycle and convert them by default during migration without losing evidence.
- Success proof: Run the same table fixture before conversion, after conversion, with opt-out and after revert; compare routing and proof.

## 2. Acceptance Criteria

- **AC-1**: One shared reader parses canonical bullets and ID/criterion tables in acceptance sections including TRI-A-001, escaped pipes, extra columns and mixed IDs. It ignores fenced examples and unrelated tables and reports missing, malformed and duplicate rows distinctly.
- **AC-2**: Before conversion or with --keep-legacy-ids, planning, next, work orders, QA, drift, review and shipping resolve the same story-scoped IDs. Four open gates remain open; the table alone never sends the story to re-planning. Missing or failing evidence still blocks delivery.
- **AC-3**: Migration preview shows a deterministic per-story old/new map using the lowest unused AC-n in document order. Conversion preserves canonical IDs, metadata and status, updates scoped task, document and test references and records durable aliases for immutable evidence. Duplicate IDs, ambiguous references or invalidated signatures block conversion.
- **AC-4**: Apply converts by default; --keep-legacy-ids skips only conversion. Ordinary reads never rewrite specs; new specs use AC-n. Repeat conversion is empty and revert restores original references, mappings and bytes.

## 3. Tasks

- [x] **Task 1.1**: Do: Share a core reader with source spans between graph and workflow. Change only: `agtoosa/core/criteria.py`, `agtoosa/parser/doc_parser.py`, `agtoosa/workflow/spec_model.py`, `tests/test_legacy_criteria.py`, `tests/test_spec_cli.py`. Leave alone: story ID syntax. Test: canonical, mixed, malformed and escaped fixtures. Done when: `python -m pytest -q tests/test_legacy_criteria.py tests/test_spec_cli.py` passes. Criteria: AC-1.
- [x] **Task 2.1**: Do: Use shared criteria and aliases in lifecycle checks and diagnostics. Change only: `agtoosa/workflow/spec_authoring.py`, `agtoosa/workflow/next_router.py`, `agtoosa/workflow/spec_quality.py`, `agtoosa/workflow/work_order.py`, `agtoosa/workflow/debug_qa.py`, `agtoosa/workflow/spec_drift.py`, `agtoosa/core/lifecycle.py`, `tests/test_legacy_criteria_flow.py`, `tests/test_next_router.py`, `tests/test_spec_drift.py`, `tests/test_work_order.py`. Leave alone: approval policy. Test: four live gates, passing, missing and failing proof. Done when: `python -m pytest -q tests/test_legacy_criteria_flow.py tests/test_next_router.py tests/test_spec_drift.py tests/test_work_order.py` passes. Criteria: AC-2.
- [x] **Task 3.1**: Do: Plan scoped edits and persist reversible mappings through the journal. Change only: `agtoosa/workflow/criteria_conversion.py`, `tests/test_criteria_conversion.py`. Leave alone: signed records and unrelated text. Test: ID collisions, shared IDs across stories, signed approvals. Done when: `python -m pytest -q tests/test_criteria_conversion.py` passes. Criteria: AC-3.
- [x] **Task 4.1**: Do: Connect conversion and opt-out to the migration CLI and document aliases. Change only: `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/commands/onboarding.py`, `agtoosa/cli/platform_cmds.py`, `README.md`, `tests/test_criteria_migration.py`, `tests/test_legacy_criteria_flow.py`. Leave alone: ordinary reads. Test: proof parity before, after, skipped and reverted conversion. Done when: `python -m pytest -q tests/test_criteria_migration.py tests/test_legacy_criteria_flow.py` passes. Criteria: AC-1, AC-2, AC-3, AC-4.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Read criteria | 1.1 | none | `agtoosa/core/criteria.py`, `agtoosa/parser/doc_parser.py`, `agtoosa/workflow/spec_model.py`, `tests/test_legacy_criteria.py`, `tests/test_spec_cli.py` | `python -m pytest -q tests/test_legacy_criteria.py tests/test_spec_cli.py` | none | none |
| WP-2 | Preserve proof | 2.1 | WP-1 | `agtoosa/workflow/spec_authoring.py`, `agtoosa/workflow/next_router.py`, `agtoosa/workflow/spec_quality.py`, `agtoosa/workflow/work_order.py`, `agtoosa/workflow/debug_qa.py`, `agtoosa/workflow/spec_drift.py`, `agtoosa/core/lifecycle.py`, `tests/test_legacy_criteria_flow.py`, `tests/test_next_router.py`, `tests/test_spec_drift.py`, `tests/test_work_order.py` | `python -m pytest -q tests/test_legacy_criteria_flow.py tests/test_next_router.py tests/test_spec_drift.py tests/test_work_order.py` | none | none |
| WP-3 | Map references | 3.1 | WP-1 | `agtoosa/workflow/criteria_conversion.py`, `tests/test_criteria_conversion.py` | `python -m pytest -q tests/test_criteria_conversion.py` | none | none |
| WP-4 | Convert by default | 4.1 | WP-2, WP-3 | `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/commands/onboarding.py`, `agtoosa/cli/platform_cmds.py`, `README.md`, `tests/test_criteria_migration.py`, `tests/test_legacy_criteria_flow.py` | `python -m pytest -q tests/test_criteria_migration.py tests/test_legacy_criteria_flow.py` | none | none |

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Inputs | Spoofing, tampering | Bind aliases to one story and reject ambiguous proof. |
| Audit | Repudiation, information disclosure | Report operation IDs and counts, not file contents or secrets. Keep backups private. |
| Execution | Denial of service, elevation of privilege | Bound inputs and never run project-supplied commands during inspection. |

## 4. Dependencies

- After DEV-392. Use synthetic examples, not customer files.

## Approval

- 2026-12-31: approved by Navid (spec 8beec5d59621), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_legacy_criteria.py tests/test_spec_cli.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_legacy_criteria_flow.py tests/test_next_router.py tests/test_spec_drift.py tests/test_work_order.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_criteria_conversion.py` passed (exit 0)
- 2026-12-31 Task 4.1: `python -m pytest -q tests/test_criteria_migration.py tests/test_legacy_criteria_flow.py` passed (exit 0)
