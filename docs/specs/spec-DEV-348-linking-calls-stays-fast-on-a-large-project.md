# DEV-348: Linking calls stays fast on a large project

> **Cycle:** DEV-348  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** story

---

## Interview

No interview was held: Navid asked for this spec on 2026-12-30 ("next ag-specs") in answer to a proposal to fix the slow linking, so this spec has no `Interview: required` line.

### Found without asking

- `resolve_all_symbols` in `agtoosa/parser/resolver.py` goes through every symbol of the project for each call whose name was imported, and again for each package the calling file imports. The work grows with calls times symbols.
- Both searches only accept symbols with the name of the call, so a list of symbols per name gives the same answers.
- Measured on 2026-12-30 on the installed pandas package (1,365 indexed files, 29,660 classes and functions, 211,587 calls), one clean build each, on a 4-core cloud machine:

| Build | Linking | Whole build |
|---|---|---|
| Before | 160.9s | 200.4s |
| Trial with a list per name (two other builds running) | 7.7s | 55.5s |
| Finished change | 5.1s | 37.9s |

- Every edge of the three graphs was the same (source, target, type, provenance and metadata compared).
- The gain depends on the project. On a part of the Python standard library (319 files) linking takes only 4.0s of 16.5s today.

### Assumptions

These were chosen by Claude, not by Navid, and are easy to change later.

- Only linking calls is in scope. After this change reading files is the slowest step (most of the 38 seconds above); reading several files at the same time would be a separate story.
- The graph must not change at all, so a faster rule that links calls differently is not acceptable.
- The test counts how much work is done instead of timing it, because timings vary between CI machines.

## 1. Goal Contract

- Outcome: Linking calls takes time in proportion to the number of calls instead of calls times symbols, and the graph is exactly the same as before.
- Success proof: `python -m pytest tests/test_link_speed.py -q` passes, and the pandas measurement above is repeated and recorded in this spec.

## 2. Acceptance Criteria

- **AC-1**: Adding symbols with names that no call uses does not add comparisons to linking a call, both for imported names and for imported packages.
- **AC-2**: For the same source files the graph has the same edges as before, including the order of the candidates of an ambiguous call.
- **AC-3**: The pandas measurement is repeated with the finished change. Linking takes at most a tenth of today's time on the same machine, and both numbers are recorded in this spec.

## 3. Tasks

- [x] **Task 1**: Do: in `resolve_all_symbols`, group the scoped symbols by name once, keep their order, and look up only the called name in the two places that now go through all of them. Change only: `agtoosa/parser/resolver.py`, `tests/test_link_speed.py`. Leave alone: which calls are linked, `PARSER_VERSION`, Swift linking and the progress calls. Test: comparisons do not grow with unrelated symbols; imported, package, ambiguous and unresolved calls give the edges they give today. Done when: `python -m pytest tests/test_link_speed.py tests/test_symbol_resolution.py tests/test_workspace_aliases.py tests/test_index_publication.py -q` passes. (AC-1, AC-2)
- [x] **Task 2**: Do: build the graph of the same pandas version before and after on one machine, compare all edges and record the times. Change only: `docs/specs/spec-DEV-348-linking-calls-stays-fast-on-a-large-project.md`. Leave alone: `BENCHMARKS.md`, which covers retrieval. Test: the edges are identical. Done when: the table above has a row for the finished change. (AC-2, AC-3)

## 4. Dependencies

- DEV-347 (shipped): its progress for the linking step stays as it is.

## Approval

- 2026-12-30: approved by Claude (spec 96b8f9307397), recorded by an agent
