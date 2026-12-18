# DEV-183: Token and cost usage reporting by model

> **Status:** ✅ Done  
> **Wave:** 3 (framework tooling)  
> **Tracker:** [sky2464/Agtoosa#40](https://github.com/sky2464/Agtoosa/issues/40)  
> **Note:** Legacy source spec: [docs/archived/spec-DEV-183.md](https://github.com/sky2464/AgToosa-legacy/blob/3f0ea7a/docs/archived/spec-DEV-183.md).

---

## 1. Goal Contract

- **Outcome:** `agtoosa economics report` now includes a per-model breakdown.
- **Success proof:** the tests named in section 5 cover every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Each model's turns, tokens by kind and relative cost are shown.
- **AC-2**: Turns without a model are grouped as unknown.
- **AC-3**: The per-model costs add up to the total.

## 3. Tasks

- [x] **Task 183.1**: Read the model from transcripts
- [x] **Task 183.2**: Per-model rollup
- [x] **Task 183.3**: Tests

---

## 5. Delivered

Docs: docs/framework-tools.md. Tests: tests/test_devtools.py.

## 6. Legacy delta

| Legacy AC | Disposition | Reason |
|---|---|---|
| AC-001 | restored | Restored as AC-4 (Must) |
| AC-002 | restored | Restored as AC-5 (Must) |
| AC-003 | restored | Restored as AC-6 (Must) |
