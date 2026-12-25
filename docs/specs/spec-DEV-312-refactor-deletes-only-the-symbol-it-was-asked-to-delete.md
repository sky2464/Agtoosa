# DEV-312: Refactor deletes only the symbol it was asked to delete

> **Cycle:** DEV-312  
> **Status:** Build-ready  
> **Type:** story  
> **Interview:** required

---

## Interview

### Found without asking

- Prune cuts the line numbers stored at the last scan and never checks what is on those lines now. In a scratch project a dead function was renamed and put to use; `agtoosa refactor dead-code --apply` deleted it, printed "Pruned" and exited 0.
- The only check after a prune is Python syntax, plus `agtoosa graph status`. The project's tests are not run.
- Studio answers 200 when a prune was undone, so the page says "Successfully pruned".
- The scan called three functions safe to delete that were in use: `_on_event`, called by a name built at run time; `_price_tag`, used only in an HTML template; `default`, called by Python's JSON library. In this repository it calls `redirect_request` in `url_fetch.py` safe, which `urllib` calls.
- In a default install the graph has no end line for JavaScript, TypeScript, Go and Java symbols. Prune changes nothing there, but can count them as pruned.
- A rescan of this repository takes about 1.5 seconds when little changed.
- `agtoosa refactor rollback` restores whole files, so work done after a prune is lost. That belongs to DEV-313.

### Asked and answered

- **Q1**: If the code changed since the last scan, what should prune do? — **Answer:** Rescan, then prune
- **Q2**: If the rescan finds more dead code than you were shown, what may prune delete? — **Answer:** Everything it finds
- **Q3**: When there are signs a function may still be used, what should prune do? — **Answer:** Keep it, list it
- **Q4**: After prune deletes code, how should it check that your project still works? — **Answer:** Run my tests
- **Q5**: If your tests fail after several deletions, what should prune put back? — **Answer:** Only the wrong one

### Assumptions

- "Everything it finds" keeps today's confidence limit: plain `--apply` takes high confidence, and `--min-confidence medium` also takes medium. The Studio button deletes only the function on its row. Told to Navid with Q3.
- Only Python is deleted. Other languages are listed for review, because Agtoosa cannot confirm where a function ends. Told to Navid with Q4.
- When the tests already fail before the prune, nothing is deleted. With no test command, prune still runs and says "tests were not run". Told to Navid with Q4.
- The test command comes from `--test`, else from `test_command` in `.agtoosa/dispatch.json`. Studio uses the saved one only. Told to Navid with Q5.
- The search for the wrong deletion uses at most 10 extra test runs; past that everything is put back. Told to Navid with Q5.
- Each test run may take 15 minutes at most, and a run that takes longer counts as failed. If a file is edited while the tests run, prune does not overwrite that edit. Not discussed with Navid.

## 1. Goal Contract

- Outcome: A prune deletes only Python code that is dead in the files as they are now, keeps anything that shows a sign of use, and leaves the project's tests as green as they were.
- Success proof: `tests/test_prune.py` passes, including a renamed function in use that survives `--apply`, and a prune of ten functions where the tests need one: nine are deleted, that one is byte-for-byte unchanged and is listed for review.

## 2. Acceptance Criteria

- **AC-1**: When code changed since the last scan, `agtoosa refactor dead-code` with `--apply` or `--dry-run`, and Studio's prune, rescan first and work out again what is dead. When the rescan fails, or a file to be changed could not be parsed, nothing is changed, the reason is printed and the exit code is 1.
- **AC-2**: `apply_plan` deletes a Python symbol only when a function or class with that name starts and ends on the given lines in the file as it is now. Otherwise it returns status `stale_target` with the file, symbol and lines, changes no file and creates no backup. A dry run reports the same.
- **AC-3**: A symbol in any language other than Python is never deleted. It is listed as "Needs Review" with the reason, and is not counted as pruned.
- **AC-4**: A function is listed as "Needs Review" with the reason, at every confidence level, when it is a method of a class that extends a class from outside the workspace, when its name appears in a template or configuration file, or when code in the workspace looks up attributes by a name built at run time that could match it.
- **AC-5**: `--apply` deletes every symbol that is safe at the chosen confidence after the rescan, and the report names each one with its file. A current symbol is deleted as today, including its decorators, a method inside a class, and two symbols in one file. When a class and its own method are both dead, only the class's lines are removed.
- **AC-6**: With a test command, prune runs it before deleting. When it fails, nothing is deleted, the last lines of its output are shown and the exit code is 1. Prune runs it again after deleting.
- **AC-7**: Without a test command, prune deletes and prints "tests were not run" and how to set one.
- **AC-8**: When the tests fail after deleting, prune finds the symbols the tests need in at most 10 extra runs, leaves them unchanged, lists them as "Needs Review: your tests need it", and deletes the rest. The files left on disk are the ones of the last run that passed. Past 10 runs, every file is put back and the exit code is 1.
- **AC-9**: When prune is interrupted, every file is put back as it was before. When a file was edited by someone else while the tests ran, prune does not overwrite it: it stops, names the file and the backup id, and exits 1.
- **AC-10**: One prune makes one backup that holds the files as they were before it, and `agtoosa refactor rollback <id>` restores them.
- **AC-11**: Studio's prune deletes only the function that was clicked, wherever it is now, and follows AC-1 to AC-9. When nothing was deleted it answers 409 with the reason, and the page shows that reason and does not mark the row as removed. A test command in the request is ignored.
- **AC-12**: The PR repair agent returns `success: false` and `rolled_back: false` on `stale_target`, does not rescan or verify, and `agtoosa ci repair` prints that nothing was applied.

## Decisions

- **Rescan instead of refusing.** The first draft told the person to run `agtoosa graph build`. Agtoosa can do that itself, and the engine still refuses if the lines do not match.
- **Two locks, not one.** The rescan makes the list right; the engine's own check protects every caller, including ones that skip the rescan.
- **Keep when unsure.** Dead code that stays costs a little; deleted code that was in use costs a bug. Some dead code will stay until a person removes it.
- **Search by halves.** One wrong symbol out of ten needs about four to eight extra runs, not ten.
- **This replaces the first draft's weaker check for other languages.** They are not deleted at all.
- **Not in scope:** backups that overwrite each other, and a rollback that loses later work (DEV-313); deleting code in other languages; an option to always skip a symbol; the decouple command.

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Studio prune endpoint | Tampering: a page with old line numbers removes other code | The function is found again after a rescan, and the engine checks its lines before any write |
| Studio prune endpoint | Elevation of privilege: a web page makes the computer run a command | The test command comes only from the saved file; one sent in the request is ignored (AC-11) |
| Test command | Elevation of privilege: shell injection | It runs without a shell, as a list of arguments |
| Test output in the report | Information disclosure: a secret in the output | The output goes through the existing secret redaction and is cut to its last lines |
| Test command | Denial of service: tests that never end | 15 minutes per run, at most 12 runs, the whole process group is stopped |
| Studio prune endpoint | Denial of service: two prunes at once mix their files | One prune at a time per workspace; a second one is refused |
| All | Spoofing: not applicable: the session token and origin checks stay as they are | None needed |
| All | Repudiation: not applicable: an applied prune keeps its backup manifest | None needed |

Logging: messages give the path, symbol, lines and reason, never source text. No tracing or metrics are added.

Rollout: no setting and no migration. It takes effect with the next release; old backups can still be rolled back.

## 3. Tasks

- [x] **Task 1.1**: Refuse a target that is not there. **Do:** add one check that `apply_plan()` runs first, before the dry-run return, the backup and any write. For each DELETE_SYMBOL action, parse the file with `ast` and require a function, async function or class with that name whose `lineno` and `end_lineno` equal the action's lines. A file that is not `.py`, is missing or cannot be parsed fails the check too. If any action fails, return `status: stale_target`, `files_affected: 0`, empty `diffs`, no `backup_id`, and an `error` that names the file, symbol and lines. Move the line removal that `generate_diffs()` and `apply_plan()` both hold into one helper, and drop a target that lies inside another target of the same file. **Change only:** `agtoosa/refactor/engine.py`, `tests/test_refactor_engine.py`. **Leave alone:** INSERT_INTERFACE actions, the path safety checks and the backup layout, which belongs to DEV-313. **Test:** a moved, renamed and deleted symbol, a decorated function, a method, two symbols in one file, a class together with its own method, a JavaScript function, a plan with one good and one bad action, and a dry run; for each refusal compare the file bytes and check that no backup folder exists. **Done when:** `python -m pytest tests/test_refactor_engine.py -q` passes. (AC-2, AC-5)
- [x] **Task 1.2**: Keep what may be in use. **Do:** give `ZombieSymbol` a `review_reason` text, empty by default, and add it to `to_dict()`. In `analyze()`, set it and set `safe_to_delete` to false when: the file is not `.py`; the symbol is a method of a class with a base class that is not defined in the workspace, `object` excepted; its name appears as a whole word in a workspace file with the ending html, htm, jinja, jinja2, j2, vue, svelte, xml, json, toml, yaml, yml, cfg or ini, lock files and files over 1 MB excepted; or the workspace's Python code calls `getattr` or `methodcaller`, or reads `globals()`, with a name that is not a plain text constant and either the constant part of that name is a prefix or suffix of the symbol's name, or there is no constant part and the symbol is a method in the same file. Show the reason in the text report. **Change only:** `agtoosa/refactor/dead_code.py`, `tests/test_dead_code.py`. **Leave alone:** the entrypoint lists, the confidence levels and the rule that a mention in another source file makes a symbol unsafe. **Test:** the three wrong cases from the interview and one JavaScript function are kept with a reason, and a function that is truly dead is still safe. **Done when:** `python -m pytest tests/test_dead_code.py -q` passes. (AC-3, AC-4)
- [x] **Task 1.3**: Rescan, then prune, in one place. **Do:** add a module with `run_prune(root, store, min_confidence, dry_run, test_command, only)`. It takes a lock file in `.agtoosa/` for the workspace, rescans with `ParserEngine().index_workspace(clean=False)` when `stale_reason()` returns a reason, runs `analyze()`, builds the plan and calls `apply_plan()`. `only` is a path and a name, and limits the plan to that symbol. It returns the status, the reason, the deleted symbols, the symbols kept for review and the backup id. Use it in `cmd_refactor_dead_code()`: print each deleted symbol with its file, print the reason and return 1 when it stopped, and say that nothing needed changing on an empty plan. **Change only:** `agtoosa/refactor/prune.py`, `agtoosa/cli/refactor_cmd.py`, `tests/test_prune.py`, `docs/architecture-map.md`. **Leave alone:** the decouple command, the JSON and SARIF output and the list without `--apply` or `--dry-run`. **Test:** a renamed function in use survives, a moved dead function is deleted at its new place, a function that died after the scan is deleted and named, a rescan that raises changes nothing, and a second prune is refused while the first holds the lock. **Done when:** `python -m pytest tests/test_prune.py tests/test_dead_code.py -q` passes. (AC-1, AC-5)
- [x] **Task 1.4**: Run the tests before and after. **Do:** add `--test` to `agtoosa refactor dead-code`, and read `test_command` from `.agtoosa/dispatch.json` when it is not given. Split it with `shlex` and run it without a shell in the workspace, with the process limits and the environment that the dispatcher already uses for test commands and 15 minutes at most. Before the prune, a failure stops it. After the prune, a failure puts the files back; the search follows in Task 1.5. Put the files back on `KeyboardInterrupt` and on any error too. Before putting a file back, compare it with what prune wrote; if it differs, leave it and stop with its name and the backup id. Print "tests were not run" when there is no command. Never run tests for `--dry-run`. **Change only:** `agtoosa/refactor/prune.py`, `agtoosa/cli/main.py`, `agtoosa/cli/refactor_cmd.py`, `tests/test_prune.py`, `tests/fixtures/surface/commands.json`. **Leave alone:** the dispatcher and the format of `.agtoosa/dispatch.json`. **Test:** tests that fail before, tests that fail after, no command, an interrupt during the second run, and a file edited during the second run. **Done when:** `python -m pytest tests/test_prune.py -q` passes. (AC-6, AC-7, AC-9)
- [x] **Task 1.5**: Put back only the wrong one. **Do:** when the tests fail after deleting more than one symbol, test the first half of the group on top of what already passed. When it passes, keep it and look in the second half, which must hold a wrong symbol; when it fails, look in the first half and then test the second. A group of one that fails is a symbol the tests need. Build every state from the files as they were before the prune, never from an earlier attempt. Stop after 10 extra runs and put everything back. Make one backup per prune, holding the original files, and return its id. **Change only:** `agtoosa/refactor/prune.py`, `agtoosa/refactor/engine.py`, `tests/test_prune.py`. **Leave alone:** the backup folder layout. **Test:** one wrong symbol out of ten, two wrong ones in different halves, only one symbol and it is wrong, more runs than the limit, and a rollback of the result that restores the original bytes. **Done when:** `python -m pytest tests/test_prune.py tests/test_refactor_engine.py -q` passes. (AC-8, AC-10)
- [x] **Task 1.6**: Make Studio follow the same rule. **Do:** in the `/api/refactor/prune` handler, call `run_prune` with `only` set to the path and name from the request, and the saved test command. Answer 200 when the function was deleted or for a dry run, and 409 with the `error` text otherwise. In `triggerStudioPrune`, on 409 show that text and leave the row as it is; on 200 also say whether the tests ran. Show the review reason on "Needs Review" rows. **Change only:** `agtoosa/graph/server.py`, `agtoosa/graph/visualizer.py`, `agtoosa/graph/web/js/radar_view.js`, `tests/test_studio_server.py`, `tests/test_studio_scripts.py`. **Leave alone:** the session token check, the decouple endpoint and the page layout. **Test:** old line numbers still delete the right function, a function now in use answers 409 with an unchanged file, a test command in the request is not run, and the page keeps the row on 409. **Done when:** `python -m pytest tests/test_studio_server.py tests/test_studio_scripts.py -q` passes. (AC-11)
- [x] **Task 1.7**: Stop the repair agent on a refusal. **Do:** in `apply_and_verify()`, when the status is `stale_target` or `noop`, leave `plan.applied` false and return at once with `success: False`, `rolled_back: False`, `verified: False`, `stale` true only for `stale_target`, and the text in `reason` and `error`. In the repair command, print `Not applied:` and the reason when `rolled_back` is not true. **Change only:** `agtoosa/repair/agent.py`, `agtoosa/cli/lifecycle_cmd.py`, `tests/test_pr_repair.py`. **Leave alone:** the fingerprint check before the apply and the rollback after a failed verification. **Test:** with an engine that returns `stale_target`, check the result, that no rescan ran and what the command prints. **Done when:** `python -m pytest tests/test_pr_repair.py tests/test_repair_verification.py -q` passes. (AC-12)
- [x] **Task 1.8**: Explain it in the docs. **Do:** add at most ten lines on `agtoosa refactor dead-code --apply`: the rescan, what is kept for review, the test command and where it is saved, and how to undo. **Change only:** `docs/power-users.md`. **Leave alone:** the CI gate section. **Test:** run each command the text names once in a scratch project; no new test file. **Done when:** `python -m pytest tests/test_prune.py -q` passes. (AC-5, AC-7)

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

## Approval

- 2026-12-24: approved by Navid (spec 5baba7735e31), recorded by an agent

## Evidence

- 2026-12-24 Task 1.1: `.venv/bin/python -m pytest -q -n 4 tests/test_refactor_engine.py` passed (exit 0)
- 2026-12-24 Task 1.2: `.venv/bin/python -m pytest -q -n 4 tests/test_dead_code.py` passed (exit 0)
- 2026-12-24 Task 1.3: `.venv/bin/python -m pytest -q -n 4 tests/test_prune.py tests/test_dead_code.py` passed (exit 0)
- 2026-12-24 Task 1.4: `.venv/bin/python -m pytest -q -n 4 tests/test_prune.py` passed (exit 0)
- 2026-12-24 Task 1.5: `.venv/bin/python -m pytest -q -n 4 tests/test_prune.py tests/test_refactor_engine.py` passed (exit 0)
- 2026-12-24 Task 1.6: `.venv/bin/python -m pytest -q -n 4 tests/test_studio_server.py tests/test_studio_scripts.py tests/test_studio_security.py tests/test_studio_auth.py` passed (exit 0)
- 2026-12-24 Task 1.7: `.venv/bin/python -m pytest -q -n 4 tests/test_pr_repair.py tests/test_repair_verification.py` passed (exit 0)
- 2026-12-24 Task 1.8: `.venv/bin/python -m pytest -q -n 4 tests/test_prune.py` passed (exit 0)
