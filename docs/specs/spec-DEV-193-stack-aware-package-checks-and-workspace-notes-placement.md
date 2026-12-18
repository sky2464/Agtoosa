# DEV-193: Stack-aware package checks and workspace notes placement

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#50](https://github.com/sky2464/Agtoosa/issues/50)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-193.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-193.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa stack` reports package-manager inconsistencies and misplaced workspace notes.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Lockfiles from different managers, a packageManager mismatch and a missing lockfile are reported.
- **AC-2**: Notes at the repository root are reported with a suggested home under docs/notes.
- **AC-3**: A clean repository reports nothing.

- **AC-4**: WHEN the project has no Node manifest THE SYSTEM SHALL not run npm checks (restored from legacy AC-001, Must)
- **AC-5**: THE SYSTEM SHALL detect stacks from manifests and choose checks from that list (restored from legacy AC-002, Must)

## 3. Tasks

- [x] **Task 193.1**: Detect JavaScript, Python, Go and Rust manifests and lockfiles
- [x] **Task 193.2**: Notes placement rule
- [x] **Task 193.3**: Tests — _Requirements: AC-4, AC-5_

---

## 5. Delivered

Legacy delta reconciled by DEV-265: restored criteria are listed under Legacy delta.

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

Notes location decision: workspace notes live under `docs/notes`; no other notes path is used.

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | waived | Covered by AC-2; notes location unified on docs/notes |
