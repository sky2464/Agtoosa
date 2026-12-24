# DEV-312: Refactor deletes only the symbol it was asked to delete

> **Cycle:** DEV-312  
> **Status:** Planned  
> **Type:** story

---

## 1. Goal Contract

- Outcome: A prune never removes lines that no longer hold the named symbol; it refuses and changes nothing.
- Success proof: `tests/test_refactor_engine.py` passes, including a file edited after the graph was built, where the prune is refused and the file is byte-for-byte unchanged.

## 2. Acceptance Criteria

- **AC-1**: For a Python file, a delete is applied only when a function or class with the given name starts and ends on the given lines in the file as it is now. Otherwise `apply_plan` returns status `stale_target`, names the file, symbol and lines, and says to run `agtoosa graph build`.
- **AC-2**: For any other language, a delete is applied only when the symbol's name appears as a whole word on the given start line and both lines are inside the file. Otherwise the result is `stale_target`.
- **AC-3**: When one action in a plan is stale, no file in the plan is changed and no backup is created. A dry run reports the same `stale_target` result.
- **AC-4**: `agtoosa refactor dead-code --apply` prints the reason and exits 1 on `stale_target`, and never prints that symbols were pruned. When there is nothing to change it says so and exits 0.
- **AC-5**: Studio's prune endpoint answers 409 with the reason on `stale_target` and on `rolled_back_on_failure`. The page shows that reason and does not mark the row as removed.
- **AC-6**: The PR repair agent returns `success: false` and `rolled_back: false` on `stale_target`, does not re-index or verify, and `agtoosa repair` prints that nothing was applied.
- **AC-7**: A current symbol is still deleted as today, including its decorators, a method inside a class, and two symbols in one file.
- **AC-8**: When a plan deletes a class and a method inside that class, only the class's own lines are removed and the code after it is unchanged.

## Decisions

- **Check the symbol, not a file hash.** An edit elsewhere in the file should not block a correct prune, so the check is on the symbol's own lines.
- **Other languages get a weaker check.** There is no parser for them in the default install. The name must be on the start line; the end line is only checked to be inside the file.
- **Nested targets are fixed here.** Deleting a class and its method in one plan removes lines after the class, which breaks the same promise.
- **Not in scope:** choosing which symbols count as dead code.

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Studio prune endpoint | Tampering: a page with old line numbers removes other code | The symbol is checked in the file as it is now, before any write; token, origin and path checks stay as they are |
| Studio prune endpoint | Information disclosure: the refusal shows file content | The reason gives only the path, symbol name and line numbers |
| All | Spoofing | not applicable: the existing session token check is unchanged |
| All | Repudiation | not applicable: a refusal changes nothing, and an applied change keeps its backup manifest |
| All | Denial of service | not applicable: one local file is read per action |
| All | Elevation of privilege | not applicable: no new action or permission is added |

Logging: a refusal prints the path, symbol and lines, never source text. No tracing or metrics are added.

## 3. Tasks

- [ ] **Task 1.1**: Refuse a stale target before writing. **Do:** add one check that `apply_plan()` runs first, before the dry-run return, the backup and any write. For a `.py` file, parse it with `ast` and require a function, async function or class with that name whose `lineno` and `end_lineno` equal the action's lines. For any other file, require both lines to be inside the file and the name to be a whole word on the start line. A missing or unparsable file is also stale. If any action is stale, return `status: stale_target`, `files_affected: 0`, empty `diffs`, no `backup_id`, and an `error` that names the file, symbol and lines and says to run `agtoosa graph build`. **Change only:** `agtoosa/refactor/engine.py`, `tests/test_refactor_engine.py`. **Leave alone:** INSERT_INTERFACE actions, the path safety checks and the backup layout, which belongs to DEV-313. **Test:** cover a shifted, renamed and deleted symbol, a decorated function, a method, two symbols in one file, a JavaScript function, a plan with one good and one stale action, and a dry run. For each refusal, compare the file bytes and check that no backup folder exists. **Done when:** `python -m pytest tests/test_refactor_engine.py -q` passes. (AC-1, AC-2, AC-3, AC-7)
- [ ] **Task 1.2**: Delete nested symbols once. **Do:** when one delete target lies inside another in the same file, delete only the outer one. Use one shared helper for the line removal in `generate_diffs()` and `apply_plan()`, which hold two copies of it today. **Change only:** `agtoosa/refactor/engine.py`, `tests/test_refactor_engine.py`. **Leave alone:** how decorators above a symbol are removed. **Test:** a plan that deletes a class and its own method leaves the functions after the class unchanged, and the dry-run diff matches the applied result. **Done when:** `python -m pytest tests/test_refactor_engine.py -q` passes. (AC-7, AC-8)
- [ ] **Task 1.3**: Report the refusal on the command line. **Do:** in `cmd_refactor_dead_code()`, on `stale_target` print the `error` text and return 1, for both `--apply` and `--dry-run`. On `noop` print that nothing needed changing and return 0, without reading `backup_id`. **Change only:** `agtoosa/cli/refactor_cmd.py`, `tests/test_dead_code.py`. **Leave alone:** the decouple command and the text printed after a successful prune. **Test:** edit the file after building the graph, then check the exit code, the printed reason and that the word Pruned is absent; add one `noop` case. **Done when:** `python -m pytest tests/test_dead_code.py -q` passes. (AC-4)
- [ ] **Task 1.4**: Stop the repair agent on a refusal. **Do:** in `apply_and_verify()`, when the status is `stale_target` or `noop`, leave `plan.applied` false and return at once with `success: False`, `rolled_back: False`, `stale` true only for `stale_target`, `verified: False`, and the same text in `reason` and `error`. In the repair command, print `Not applied:` and the reason when `rolled_back` is not true, instead of saying a rollback ran. **Change only:** `agtoosa/repair/agent.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_pr_repair.py`. **Leave alone:** the fingerprint check that runs before the apply, and the rollback after a failed verification. **Test:** with an engine that returns `stale_target`, check the result, that no re-index ran and what the command prints. **Done when:** `python -m pytest tests/test_pr_repair.py tests/test_repair_verification.py -q` passes. (AC-6)
- [ ] **Task 1.5**: Show the refusal in Studio. **Do:** in the `/api/refactor/prune` handler, send the engine result with status 409 when its status is `stale_target` or `rolled_back_on_failure`, and 200 otherwise. In `triggerStudioPrune`, on 409 show the `error` text in the toast and leave the row as it is; on a 200 whose status is `noop`, say nothing was changed. **Change only:** `agtoosa/graph/server.py`, `agtoosa/graph/web/js/radar_view.js`, `tests/test_studio_server.py`, `tests/test_studio_scripts.py`. **Leave alone:** the session token check, the decouple endpoint and the page layout. **Test:** the server test posts old line numbers and expects 409 with an unchanged file; the script test feeds a 409 reply and checks the toast and the row. **Done when:** `python -m pytest tests/test_studio_server.py tests/test_studio_scripts.py -q` passes. (AC-5)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/graph/server.py`: `run_studio_server`, `_refusal`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`, `_serve` in `agtoosa/cli/scan_cmd.py`
  - Tests: `test_server_agent_enforce_endpoint` in `tests/test_genesis_onboarding.py`, `test_studio_over_a_scan_is_read_only` in `tests/test_scan.py`, `serve` in `tests/test_studio_api.py` and 8 more
- `agtoosa/refactor/engine.py`: `apply_plan`, `create_dead_code_plan`, `RefactorEngine`
  - Called by: `main` in `agtoosa/cli/main.py`, `cmd_refactor_decouple` in `agtoosa/cli/refactor_cmd.py`, `cmd_refactor_dead_code` in `agtoosa/cli/refactor_cmd.py` and 7 more
  - Tests: `setUp` in `tests/test_refactor_engine.py`, `test_create_dead_code_plan` in `tests/test_refactor_engine.py`, `test_dry_run_diff_generation` in `tests/test_refactor_engine.py` and 12 more
- `agtoosa/repair/agent.py`: `PRAgentRepairEngine`, `apply_and_verify`, `propose_action`
  - Called by: `cmd_ci_repair` in `agtoosa/cli/lifecycle_cmd.py`, `handle_tool_call` in `agtoosa/mcp/server.py`
  - Tests: `setUp` in `tests/test_pr_repair.py`, `test_synthesize_cycle_repair` in `tests/test_pr_repair.py`, `test_synthesize_and_verify_dead_code_repair` in `tests/test_pr_repair.py` and 7 more
- `agtoosa/cli/refactor_cmd.py`: `cmd_refactor_dead_code`, `cmd_refactor_backups`, `cmd_refactor_rollback`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_cli_refactor_dead_code` in `tests/test_dead_code.py`, `test_cli_dry_run_diff_gating` in `tests/test_dead_code.py`, `test_cli_refactor_decouple` in `tests/test_decoupler.py` and 2 more
- `agtoosa/graph/web/js/radar_view.js`
  - Called by: nothing outside this file
  - Tests: none found
