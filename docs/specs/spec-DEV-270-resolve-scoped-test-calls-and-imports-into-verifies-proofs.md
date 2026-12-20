# DEV-270: Resolve scoped test calls and imports into verifies proofs

> **Cycle:** DEV-270  
> **Status:** Build-ready  
> **Type:** story

---

## Problem Statement

The baseline graph report shows `Code Units Verified: 31%` and a High test verification risk warning. At baseline, 758 test call edges are ambiguous and 291 test import references are ambiguous, so tests that exercise scoped methods or same-named symbols do not produce `verifies` edges. Resolver changes must keep real ambiguity ambiguous and only add proof when one binding is unique.

---

## 1. Goal Contract

- Outcome: Test call and import resolution emits verifies edges only when a test reference binds to one production symbol, eliminating avoidable ambiguous test edges and increasing the verified-unit ratio reported by the health scorecard.
- Success proof: tests/test_symbol_resolution.py and tests/test_metrics.py pass, and a clean agtoosa graph build followed by agtoosa graph report shows fewer ambiguous test edges and a verified-unit ratio of at least 35%.

## 2. Acceptance Criteria

- **AC-1**: A call from a test file to a method name resolves to one production method when the test file imports the owning class and that class exposes exactly one method with the called name; the resolver writes a resolved call edge and a verifies edge.
- **AC-2**: When two imported classes in the same test file both expose the called method name, the resolver leaves the call ambiguous, stores both candidate ids, and writes no verifies edge.
- **AC-3**: A test import that matches one candidate in the imported module resolves to that candidate and writes a verifies edge even when other modules define the same short name.
- **AC-4**: A test in tests/test_symbol_resolution.py asserts that ambiguous test calls never create verifies edges and unique scoped matches do.
- **AC-5**: After agtoosa graph build, agtoosa graph report shows zero ambiguous test imports that match one module-scoped candidate and a verified-unit ratio of at least 35%, up from the 31% baseline.

## 3. Tasks

- [x] **Task 1.1**: In agtoosa/parser/resolver.py, collect methods per production class and map test-file imported class names to their classes, including simple assignment of class constructor results.
- [x] **Task 1.2**: Resolve a test call to a production method only when the imported class or assigned receiver yields one method candidate; keep conflicting candidates ambiguous with metadata and emit no verifies edge.
- [x] **Task 1.3**: Resolve test imports by module scope before global short-name matching and emit test_import_proof verifies edges only for unique matches.
- [x] **Task 1.4**: Add tests in tests/test_symbol_resolution.py for unique method resolution, conflicting classes, scoped import resolution and ambiguous rejection.
- [ ] **Task 1.5**: Rebuild the graph and record ambiguous test edge counts and the verified-unit ratio change in the delivered section.

## 4. Dependencies

- None recorded.

## Approval

- 2026-12-18: approved by Navid (spec b8883be0a48a)

## Evidence

- 2026-12-19 Task 1.1: `.venv/bin/python -m pytest tests/test_symbol_resolution.py tests/test_workspace_aliases.py tests/test_index_publication.py -q` passed (exit 0)
- 2026-12-19 Task 1.2: `.venv/bin/python -m pytest tests/test_symbol_resolution.py tests/test_workspace_aliases.py tests/test_index_publication.py -q` passed (exit 0)
- 2026-12-19 Task 1.3: `.venv/bin/python -m pytest tests/test_symbol_resolution.py tests/test_workspace_aliases.py tests/test_index_publication.py -q` passed (exit 0)
- 2026-12-19 Task 1.4: `.venv/bin/python -m pytest tests/test_symbol_resolution.py -q` passed (exit 0)
