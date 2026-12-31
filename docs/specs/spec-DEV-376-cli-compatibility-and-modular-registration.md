# DEV-376: CLI compatibility and modular registration

> **Cycle:** DEV-376  
> **Status:** Build-ready  
> **Target version:** 0.0.9  
> **Change:** fix  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Audit findings 17, 19, 20 at 75a561c: Capture CLI parsing, JSON, exit code and installed wheel behavior for representative commands; Isolate feature-lens tests in disposable workspaces without touching the developer database; Extract command registration and dispatch by domain without changing public behavior or adding dependencies.

### Asked and answered

- **Q1**: Which release split? — **Answer:** A: eight correctness stories in 0.0.8 and four stabilization stories in 0.0.9.
- **Q2**: Which delivery authority? — **Answer:** B: autonomous implementation, merge and publication after all gates pass.

### Assumptions

- Use isolated worktrees, preserve workspace boundaries and redaction, and leave release records to the coordinator. Defer new features.

## 1. Goal Contract

- Outcome: CLI compatibility and modular registration for local developers and automation without breaking existing public contracts.
- Success proof: python -m pytest tests/test_cli_contracts.py tests/test_installed_contracts.py -q; python -m pytest tests/test_feature_lens.py -q; python -m pytest tests/test_cli_contracts.py -q with linked regression evidence.

## 2. Acceptance Criteria

- **AC-1**: Capture CLI parsing, JSON, exit code and installed wheel behavior for representative commands.
- **AC-2**: Isolate feature-lens tests in disposable workspaces without touching the developer database.
- **AC-3**: Extract command registration and dispatch by domain without changing public behavior or adding dependencies.

## 3. Tasks

- [x] **Task 1.1**: Do: Capture CLI parsing, JSON, exit code and installed wheel behavior for representative commands. Change only: `tests/test_cli_contracts.py`, `tests/test_installed_contracts.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_cli_contracts.py tests/test_installed_contracts.py -q` passes (AC-1).
- [x] **Task 1.2**: Do: Isolate feature-lens tests in disposable workspaces without touching the developer database. Change only: `tests/test_feature_lens.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_feature_lens.py -q` passes (AC-2).
- [x] **Task 1.3**: Do: Extract command registration and dispatch by domain without changing public behavior or adding dependencies. Change only: `agtoosa/cli/main.py`, `agtoosa/cli/registry.py`, `agtoosa/cli/commands/`, `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_cli_contracts.py`. Leave alone: other domains, shared release records and unrelated edits. Test: cover success and failure in isolation. Done when `python -m pytest tests/test_cli_contracts.py -q` passes (AC-3).

## 4. Dependencies

- Depends on: DEV-367, DEV-369, DEV-373, DEV-374, DEV-375.

## Work Packages

| id | title | tasks | depends_on | owned_files | verification | role | tier |
|---|---|---|---|---|---|---|---|
| WP-1 | Capture CLI parsing | 1.1 | — | `tests/test_cli_contracts.py`, `tests/test_installed_contracts.py` | `python -m pytest tests/test_cli_contracts.py tests/test_installed_contracts.py -q` | builder | standard |
| WP-2 | Isolate feature-lens tests in disposable workspaces without touching the developer database | 1.2 | — | `tests/test_feature_lens.py` | `python -m pytest tests/test_feature_lens.py -q` | builder | standard |
| WP-3 | Extract command registration and dispatch by domain without changing public behavior or adding dependencies | 1.3 | WP-1, WP-2 | `agtoosa/cli/main.py`, `agtoosa/cli/registry.py`, `agtoosa/cli/commands/`, `agtoosa/cli/graph_cmd.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_cli_contracts.py` | `python -m pytest tests/test_cli_contracts.py -q` | builder | standard |

## Approval

- 2026-12-31: approved by Perplexity (spec 66d4623fd72c), recorded by an agent
- 2026-12-31: approved by Perplexity (spec d714531e50ea), recorded by an agent

## Amendments

- 2026-12-31: Queue now; reapprove in the isolated build branch together with regression tests for all three criteria. (after approval; needs re-approval)

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_cli_contracts.py tests/test_installed_contracts.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_feature_lens.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_cli_contracts.py -q` passed (exit 0)
