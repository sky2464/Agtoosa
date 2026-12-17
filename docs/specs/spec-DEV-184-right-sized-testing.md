# DEV-184: Right-Sized Testing — Tests Only When Needed or Asked

> **Cycle:** DEV-184  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#41](https://github.com/sky2464/Agtoosa/issues/41)

## 1. Goal Contract

- Outcome: a change only triggers tests when it needs them or someone asks, and the relevant tests are named.
- Success proof: `agtoosa test scope` says required, not needed, skipped or unknown with a reason.

## 2. Acceptance Criteria

- **AC-1**: Docs-only and config-only changes report "not needed".
- **AC-2**: A source change is "required" and lists the tests named for the module, falling back to tests that import it.
- **AC-3**: `--ask` always requires tests; `--skip` is explicit and reported.
- **AC-4**: When what changed cannot be determined the verdict is "unknown", never "not needed".

## 3. Tasks

- [ ] **Task 1.1**: Classifier and decision (`agtoosa/workflow/testing_scope.py`)
- [ ] **Task 1.2**: `agtoosa test scope`

> Note: the original legacy spec for this story is in a private repository and was not available; these criteria are derived from the story title and the current codebase.

---

## 5. Delivered

Docs: docs/framework-safety.md. Tests: tests/test_framework_safety.py.
