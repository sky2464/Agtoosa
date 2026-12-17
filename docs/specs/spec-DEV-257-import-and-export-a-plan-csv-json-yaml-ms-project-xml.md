# DEV-257: Import and export a plan (CSV, JSON, YAML, MS Project XML)

> **Status:** ✅ Done  
> **Wave:** 3 (planning)  
> **Tracker:** [sky2464/Agtoosa#145](https://github.com/sky2464/Agtoosa/issues/145)

---

## 1. Goal Contract

- **Outcome:** `agtoosa plan import|export` works offline on `docs/plan/plan.json`, deterministic, with no model and no network.
- **Success proof:** `tests/test_plan.py` covers every acceptance criterion below.

## 2. Acceptance Criteria

- **AC-1**: Dry run writes nothing.
- **AC-2**: Import then undo leaves the plan byte-identical.
- **AC-3**: Every dropped column appears in a loss report; invalid rows are reported and skipped, never guessed.
- **AC-4**: Imported text is treated as untrusted input; Excel is not read by the core and the error says to save as CSV.

## 3. Tasks

- [x] **Task 257.1**: Column mapping with synonyms and overrides
- [x] **Task 257.2**: Row validation and loss report
- [x] **Task 257.3**: Undo of the latest import
- [x] **Task 257.4**: CSV, JSON, YAML and MS Project XML readers with a DOCTYPE refusal
- [x] **Task 257.5**: Tests for each acceptance criterion

---

## 5. Delivered

Docs: docs/plan.md. Tests: tests/test_plan.py.
