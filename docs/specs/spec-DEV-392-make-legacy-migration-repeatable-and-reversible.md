# DEV-392: Make legacy migration repeatable and reversible

> **Cycle:** DEV-392  
> **Status:** Build-ready  
> **Target version:** 0.1.1  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- The fallback destination prepends docs/legacy even to prior outputs. Apply creates a transaction before checking for zero operations.

### Asked and answered

- **Q1**: Which scope? **Answer:** A: all four stories in 0.1.1, fixes first.
- **Q2**: Read or convert legacy criteria? **Answer:** A + B, clarified to convert by default with an opt-out and retain native support.
- **Q3**: Explicit or update-time repair? **Answer:** Both, with automatic cleanup unless declined.
- **Q4**: Single confirmation or automatic execution? **Answer:** A with B default: automatic verified non-breaking work, optional combined confirmation.

### Assumptions

- Standalone migration previews until `--apply`. Use disposable fixtures only. Stop on uncertainty before mutation.

## 1. Goal Contract

- Outcome: Migrate only outstanding legacy inputs and leave a completed project untouched.
- Success proof: Apply twice to a mixed temporary Git project and compare file hashes, index and manifests; revert the first run.

## 2. Acceptance Criteria

- **AC-1**: Preview is read-only. On a migrated fixture with 80 archived files, plan, tools, managed skills and specs, preview and apply return success with zero operations, no new backup or journal and no legacy/legacy paths. Mixed trees only move genuine outstanding inputs in stable order; unrelated trees still fail explicit migration.
- **AC-2**: The transaction rejects symlink escapes, collisions, changed inputs and conflicting local edits before writing. It records private backups of bytes, modes and affected Git index entries before moves, edits or creation. Injected failures restore prior state in reverse order and report any incomplete recovery.
- **AC-3**: Successful changes print a migration ID and revert command; an empty run never invents an undo ID. Repeat apply leaves hashes, index and history unchanged. Revert restores affected files and index exactly, refuses subsequent edits by default and reads older manifests.

## 3. Tasks

- [x] **Task 1.1**: Do: Filter previous outputs without hiding newly added legacy inputs. Change only: `agtoosa/workflow/legacy_migrate.py`, `tests/test_migration_repeat.py`, `tests/test_platform_tools.py`, `tests/test_existing_project.py`. Leave alone: current files. Test: mixed, completed and unrelated trees. Done when: `python -m pytest -q tests/test_migration_repeat.py tests/test_platform_tools.py tests/test_existing_project.py` passes. Criteria: AC-1.
- [x] **Task 2.1**: Do: Extend the existing manifest and preflight for reversible operations. Change only: `agtoosa/workflow/legacy_migrate.py`, `tests/test_migration_transaction.py`, `tests/test_platform_tools.py`. Leave alone: unrelated index entries. Test: path escapes, stale plans, failures after each operation. Done when: `python -m pytest -q tests/test_migration_transaction.py tests/test_platform_tools.py` passes. Criteria: AC-2.
- [x] **Task 3.1**: Do: Expose no-op text and JSON results and document recovery. Change only: `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/platform_cmds.py`, `README.md`, `tests/test_migration_repeat.py`, `tests/test_platform_tools.py`. Leave alone: update policy. Test: two CLI applies, edited files and old manifests. Done when: `python -m pytest -q tests/test_migration_repeat.py tests/test_platform_tools.py` passes. Criteria: AC-1, AC-2, AC-3.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Classify inputs | 1.1 | none | `agtoosa/workflow/legacy_migrate.py`, `tests/test_migration_repeat.py`, `tests/test_platform_tools.py`, `tests/test_existing_project.py` | `python -m pytest -q tests/test_migration_repeat.py tests/test_platform_tools.py tests/test_existing_project.py` | none | none |
| WP-2 | Journal changes | 2.1 | WP-1 | `agtoosa/workflow/legacy_migrate.py`, `tests/test_migration_transaction.py`, `tests/test_platform_tools.py` | `python -m pytest -q tests/test_migration_transaction.py tests/test_platform_tools.py` | none | none |
| WP-3 | Report and revert | 3.1 | WP-1, WP-2 | `agtoosa/workflow/legacy_migrate.py`, `agtoosa/cli/platform_cmds.py`, `README.md`, `tests/test_migration_repeat.py`, `tests/test_platform_tools.py` | `python -m pytest -q tests/test_migration_repeat.py tests/test_platform_tools.py` | none | none |

## Threat model (STRIDE)

| Boundary | Threat | Control |
|---|---|---|
| Inputs | Spoofing, tampering | Validate resolved paths and preimage hashes. |
| Audit | Repudiation, information disclosure | Report operation IDs and counts, not file contents or secrets. Keep backups private. |
| Execution | Denial of service, elevation of privilege | Bound inputs and never run project-supplied commands during inspection. |

## 4. Dependencies

- First in the wave. No changes to graph database migration or installation.

## Approval

- 2026-12-31: approved by Navid (spec 12f995430a5d), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest -q tests/test_migration_repeat.py tests/test_platform_tools.py tests/test_existing_project.py` passed (exit 0)
- 2026-12-31 Task 2.1: `python -m pytest -q tests/test_migration_transaction.py tests/test_platform_tools.py` passed (exit 0)
- 2026-12-31 Task 3.1: `python -m pytest -q tests/test_migration_repeat.py tests/test_platform_tools.py` passed (exit 0)
