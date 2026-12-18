# DEV-194: Architecture map check for the framework itself

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#51](https://github.com/sky2464/Agtoosa/issues/51)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-194.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-194.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa arch-map init|check` keeps docs/architecture-map.md in step with the modules.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: A module without an entry and an entry without a module are errors.
- **AC-2**: `init --update` keeps existing descriptions.
- **AC-3**: The repository's own map passes in the test suite.

- **AC-4**: WHEN a new `lib/*.sh` module exists without a map entry THE SYSTEM SHALL fail the check (restored from legacy AC-001, Must)
- **AC-5**: WHEN a map entry points to a missing file THE SYSTEM SHALL fail the check (restored from legacy AC-002, Must)
- **AC-6**: IF the engine is installed THEN THE SYSTEM SHALL generate the map from the graph (restored from legacy AC-003, Should)

## 3. Tasks

- [x] **Task 194.1**: Generate and parse the map
- [x] **Task 194.2**: Check for drift
- [x] **Task 194.3**: Tests including the repository's own map — _Requirements: AC-4, AC-5, AC-6_

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Should) |
