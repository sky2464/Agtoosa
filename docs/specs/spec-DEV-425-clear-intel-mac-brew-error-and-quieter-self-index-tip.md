# DEV-425: Clear Intel Mac brew error and quieter self-index tip

> **Cycle:** DEV-425  
> **Status:** Build-ready  
> **Target version:** 0.1.9  
> **Change:** fix  
> **Type:** story  
> **Interview:** decisions

---

## Interview

### Found without asking

- Post-merge checks after ea7a4c0 are clean: `agtoosa ci review --base-ref dbc01d2` found 0 issues in 32 files, 338 tests linked to the merge pass, all copies say version 0.1.8, and the Swift grammar warning is gone once the grammars are installed in `~/.local/bin/agtoosa`.
- DEV-424 dropped Intel Mac from Homebrew on purpose, but `Formula/agtoosa.rb` gives Intel Macs no `url`, so `brew install` fails with a confusing error.
- `agtoosa/cli/graph_cmd.py` prints the "Self-indexing ... to index another project" tip on every build.

### Asked and answered

- **Q1**: Which findings should the spec fix? — **Answer:** "Both (Recommended)" (Navid, 2027-01-02)

### Decisions

- **Scope**: On an Intel Mac the formula stops with a clear message that points to `uv tool install`/`pip`, and the self-index tip prints only when `.agtoosa/graph.db` does not exist yet (or with `--clean`).
- **Excluded**: Building Intel Mac binaries again, or any change to the Linux or arm64 formula branches.
- **Constraints**: The formula stays generated from `scripts/generate_homebrew_formula.py`, and the committed formula still matches what that script outputs. No new dependencies.
- **Proof**: Formula and graph CLI tests pass: `python -m pytest -q tests/test_distribution.py tests/test_update_homebrew_tap.py tests/test_cli_contracts.py`.
- **Risks**: The tap check in `scripts/update_homebrew_tap.py` might reject the new `odie` block, so it is covered by `test_the_committed_formula_can_be_checked`.
- **Open**: None.

### Assumptions

- "First build" means no graph database exists before the run, or `--clean` was passed.

## 1. Goal Contract

- Outcome: Intel Mac Homebrew users get a clear unsupported-platform message, and the self-index tip prints only when no graph exists yet
- Success proof: `python -m pytest -q tests/test_distribution.py tests/test_update_homebrew_tap.py tests/test_cli_contracts.py` passes

## 2. Acceptance Criteria

- **AC-1**: On an Intel Mac, `brew install agtoosa` stops and shows a message naming `uv tool install agtoosa` as the alternative. The generated and committed formula have an Intel branch inside `on_macos` that calls `odie` with a message naming `uv tool install agtoosa` as the alternative, and the arm64 and Linux branches stay unchanged.
- **AC-2**: The committed `Formula/agtoosa.rb` still matches what `scripts/generate_homebrew_formula.py` outputs, and it still passes the tap check.
- **AC-3**: `agtoosa graph build` in the AgToosa repo prints the self-index tip when no `.agtoosa/graph.db` exists, or with `--clean`.
- **AC-4**: When a graph already exists, a build without `--clean` does not print the tip.

## 3. Tasks

- [x] **Task 1.1**: Do: Add an Intel `odie` branch to `on_macos` in the formula template, then generate the committed formula again. Change only: `scripts/generate_homebrew_formula.py`, `Formula/agtoosa.rb`, `tests/test_distribution.py`. Leave alone: release workflows, the Linux branch. Test: assert that both the template and the committed formula contain the `odie` message. Done when: `python -m pytest -q tests/test_distribution.py tests/test_update_homebrew_tap.py` passes. Criteria: AC-1, AC-2.
- [x] **Task 1.2**: Do: Print the self-index tip only when the graph database is missing or `--clean` is set. Change only: `agtoosa/cli/graph_cmd.py`, `tests/test_cli_contracts.py`. Leave alone: the indexing logic and the other messages. Test: one temporary workspace with a graph and one without. Done when: `python -m pytest -q tests/test_cli_contracts.py` passes. Criteria: AC-3, AC-4.

## Threat model (STRIDE)

| boundary | threat | mitigation |
|---|---|---|
| graph.db existence check | Tampering: a path outside the workspace gets checked | Only check `get_default_db_path(workspace_root)`; the tip is read-only output |

## Observability

- Nothing new is logged or traced. The change only decides whether an existing stdout tip is printed, and it contains no secrets or personal data.

## 4. Dependencies

- DEV-424 (Intel Mac dropped from releases).

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/cli/next_cmd.py`: `_print_graph_notes`
  - Called by: nothing outside this file
  - Tests: none found
- `scripts/update_homebrew_tap.py`: `TapError`, `archives`, `formula_version`
  - Called by: nothing outside this file
  - Tests: `test_the_committed_formula_can_be_checked` in `tests/test_update_homebrew_tap.py`
- `agtoosa/workflow/self_update.py`: `UpdateError`, `Release`, `_HttpsOnly`
  - Called by: nothing outside this file
  - Tests: `update` in `tests/test_generator_options.py`, `test_strange_answers_are_refused` in `tests/test_generator_options.py`, `test_the_command_passes_its_flags_and_reports_a_refusal` in `tests/test_generator_options.py` and 21 more
- `agtoosa/graph/slice_engine.py`: `_graph_index`, `_SliceIndex`
  - Called by: nothing outside this file
  - Tests: none found
- `scripts/evaluate_graph_quality.py`: `_print_families`
  - Called by: nothing outside this file
  - Tests: none found

## Approval

- 2027-01-02: approved by Navid (spec 58ef820dc7a3), recorded by an agent

## Evidence

- 2027-01-02 Task 1.1: `python -m pytest -q tests/test_distribution.py tests/test_update_homebrew_tap.py` passed (exit 0)
- 2027-01-02 Task 1.2: `python -m pytest -q tests/test_cli_contracts.py` passed (exit 0)
