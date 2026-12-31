# DEV-364: Editor refactor actions work and cycle blueprints are fast

> **Cycle:** DEV-364  
> **Status:** Build-ready  
> **Target version:** 0.0.7  
> **Change:** fix  
> **Type:** quick

---

## 1. Goal Contract

- Outcome: The editor removes one unused symbol safely and lists cycle blueprints in seconds.
- Success proof: python -m pytest tests/test_decoupler.py tests/test_prune.py tests/test_extension.py -q passes, and agtoosa refactor decouple --json finishes in under 30 seconds on this repository.

## 2. Acceptance Criteria

- **AC-1**: `agtoosa refactor decouple` computes only the cycles, not communities or spectral metrics, and returns the same blueprints for the same cycles.
- **AC-2**: `agtoosa refactor dead-code --only PATH:NAME[:LINE]` with `--apply` or `--dry-run` changes only that symbol through the same checks as Studio, prints the outcome as JSON with `--json`, and exits 1 with the reason when nothing can be removed or the input is wrong.
- **AC-3**: The editor offers the prune action only on the line of a symbol the report calls safe, sends that symbol to the command line, shows the backup or the reason it was kept, offers the cycle action on a symbol or file the review names in a cycle, shows the findings of a blocked review instead of an all-clear, and never runs a failed command a second time or through a shell.

## 3. Tasks

- [x] **Task 1.1**: Do: read cycles with `detect_cycles` in the decoupler. Change only: `agtoosa/refactor/decoupler.py`, `tests/test_decoupler.py`. Leave alone: the cycle finder and the blueprints. Test: the full metrics are never computed. Done when: `python -m pytest tests/test_decoupler.py -q` passes. (AC-1)
- [x] **Task 1.2**: Do: add `--only` to the dead-code command. Change only: `agtoosa/cli/main.py`, `agtoosa/cli/refactor_cmd.py`, `agtoosa/refactor/prune.py`, `docs/power-users.md`, `tests/test_prune.py`. Leave alone: pruning without `--only`. Test: one of two dead symbols, a used symbol, bad input, a path outside the workspace. Done when: `python -m pytest tests/test_prune.py -q` passes. (AC-2)
- [x] **Task 1.3**: Do: use it from the editor. Change only: `extension/extension.js`, `extension/README.md`, `tests/test_extension.py`, `tests/extension_stub.js`. Leave alone: the other editor commands. Test: run the extension in node with a stand-in for the editor. Done when: `python -m pytest tests/test_extension.py -q` passes. (AC-3)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/refactor/prune.py`: `run_prune`, `split_wrong`, `saved_test_command`
  - Called by: `_prune_dead_code` in `agtoosa/cli/refactor_cmd.py`, `_handle_post` in `agtoosa/graph/server.py`
  - Tests: `test_a_file_that_cannot_be_parsed_is_left_alone` in `tests/test_prune.py`, `test_every_needed_function_is_found_within_the_limit` in `tests/test_prune.py`, `test_a_single_needed_function_leaves_no_trace` in `tests/test_prune.py` and 10 more
- `agtoosa/refactor/decoupler.py`: `CycleDecouplerEngine`, `analyze_cycles`, `DecouplingReport`
  - Called by: `cmd_refactor_decouple` in `agtoosa/cli/refactor_cmd.py`, `extract_graph_data` in `agtoosa/graph/visualizer.py`, `handle_tool_call` in `agtoosa/mcp/server.py` and 5 more
  - Tests: `test_acyclic_graph_decoupler` in `tests/test_decoupler.py`, `test_dependency_inversion_strategy` in `tests/test_decoupler.py`, `test_shared_kernel_strategy` in `tests/test_decoupler.py`
- `agtoosa/cli/refactor_cmd.py`: `_prune_dead_code`, `cmd_refactor_decouple`, `cmd_refactor_dead_code`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cli_refactor_dead_code` in `tests/test_prune.py`, `test_cli_dry_run_diff_gating` in `tests/test_prune.py`, `test_cli_refactor_decouple` in `tests/test_decoupler.py` and 2 more
- `agtoosa/graph/metrics.py`: `_detect_communities`, `detect_cycles`, `compute_all`
  - Called by: `cmd_graph_report` in `agtoosa/cli/graph_cmd.py`, `extract_graph_data` in `agtoosa/graph/visualizer.py`, `analyze_cycles` in `agtoosa/refactor/decoupler.py` and 3 more
  - Tests: `test_type_only_edges_prevent_false_circular_dependency_penalties` in `tests/test_enterprise_scanner.py`, `test_domain_vs_infra_hub_classification` in `tests/test_enterprise_scanner.py`, `test_deferred_calls_do_not_form_cycles` in `tests/test_grammar_adapters.py` and 9 more
- `extension/extension.js`: `AgtoosaCodeActionProvider`, `provideCodeActions`, `runAgtoosaCli`
  - Called by: nothing outside this file
  - Tests: none found

## Approval

- 2026-12-31: approved by Navid (spec a101a0be8142), recorded by an agent

## Evidence

- 2026-12-31 Task 1.1: `python -m pytest tests/test_decoupler.py -q` passed (exit 0)
- 2026-12-31 Task 1.2: `python -m pytest tests/test_prune.py -q` passed (exit 0)
- 2026-12-31 Task 1.3: `python -m pytest tests/test_extension.py -q` passed (exit 0)
