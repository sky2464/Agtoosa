# DEV-207: Configurable code-structure guardrails with enforcement levels

> **Cycle:** DEV-207  
> **Wave:** 2 (see Master-Plan queue)  
> **Status:** ✅ Done  
> **Tracker:** [sky2464/Agtoosa#63](https://github.com/sky2464/Agtoosa/issues/63)

## 1. Goal Contract

- Outcome: a project sets structure limits (file and function size, parameters, nesting, forbidden imports) per rule as off, warn or error.
- Success proof: `agtoosa structure check` exits 1 on an error-level violation and 0 on warnings unless `--strict`.

## 2. Acceptance Criteria

- **AC-1**: Rules and levels come from `.agtoosa/structure.yml`; invalid config names the bad rule.
- **AC-2**: off reports nothing, warn is a warning, error blocks.
- **AC-3**: Files matching `exclude` are skipped; files that cannot be parsed are listed as unexamined.
- **AC-4**: `structure init` writes defaults and never overwrites.

## 3. Tasks

- [x] **Task 1.1**: Rule engine (`agtoosa/workflow/structure_rules.py`)
- [x] **Task 1.2**: `agtoosa structure init|check`
> **Note:** The AgToosa-legacy repository has no spec file for this story; criteria come from the [tracker issue intake](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/updates/issue-intake-2026-12-14.md).

---

## 5. Delivered

Docs: docs/hygiene.md. Tests: tests/test_hygiene.py.
