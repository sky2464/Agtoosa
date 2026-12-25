# DEV-315: One bad request cannot stop the MCP server

> **Cycle:** DEV-315  
> **Status:** Build-ready  
> **Type:** story

---

## 1. Goal Contract

- Outcome: The MCP server answers every request it can read, with a result or a clear error, and keeps running.
- Success proof: `tests/test_mcp.py` passes with a real `agtoosa mcp` process that receives each kind of bad request and then still answers `tools/list`.

## 2. Acceptance Criteria

- **AC-1**: After each of these, the same process still answers `tools/list`: a line that is not JSON, a JSON array, a JSON number, JSON nested 200,000 levels deep, `params: null`, `arguments: null`, a wrong argument type, an unknown tool, and a tool that raises an exception or exits.
- **AC-2**: A line that cannot be parsed as JSON gets error -32700 with a null id. JSON that is not a request object gets -32600. Params or arguments that are present but are not an object get -32602. Any other failure outside a tool gets -32603 with the request's id.
- **AC-3**: A tool that fails returns a normal result with `isError: true` and a short message naming the tool and the problem, with no traceback and no secret values. The details go to stderr.
- **AC-4**: `ping` returns an empty result.
- **AC-5**: A message without an id never gets a reply, even when it fails.
- **AC-6**: Standard output carries only JSON-RPC messages, one per line, even when a tool prints text.
- **AC-7**: Successful calls return the same content as before for all listed and hidden tools. A tools/call without `arguments` still runs with an empty object.

## Decisions

- **Tool failures are results, protocol failures are errors.** This is the split the Model Context Protocol uses, and it lets the assistant read the reason and try again.
- **A JSON array is refused, not run as a batch.** The server has never supported batches.
- **Not in scope:** new tools, a newer protocol version and an HTTP transport.

## Threat model (STRIDE)

| Boundary | Threat | Mitigation |
|---|---|---|
| Client to server over stdio | Denial of service: one malformed message stops the server | Every message is checked and each failure is contained to its own reply; the 1 MB line limit stays |
| Tool error to client | Information disclosure: a traceback or secret reaches the assistant | The reply has a short redacted message; details go to stderr after the same redaction |
| Tool output | Tampering: printed text corrupts the message stream | Text printed by a tool never reaches standard output |
| All | Spoofing | not applicable: the client starts the server itself over stdio |
| All | Repudiation | not applicable: a local, single-user process |
| Hidden and write tools | Elevation of privilege | not applicable: the read-only and write-tool checks are unchanged and still run first |

Logging: one stderr line per failed tool call with the tool name and error type, after secret redaction. No tracing or metrics are added.

## 3. Tasks

- [x] **Task 1.1**: Check each message before using it. **Do:** at the top of `handle_message()`: a message that is not an object, or has no text `method`, gets -32600; `params` that is present but not an object gets -32602. For `tools/call`, a missing tool name, or `arguments` that is present but not an object, gets -32602; missing `arguments` means an empty object. Answer `ping` with an empty result. A message without an id returns None in every case, except one that is not an object, which gets -32600 with a null id. **Change only:** `agtoosa/mcp/server.py`, `tests/test_mcp.py`. **Leave alone:** the tool list, the protocol version and the replies to valid requests. **Test:** call `handle_message()` directly with each bad shape, with and without an id, and check the code and id. **Done when:** `python -m pytest tests/test_mcp.py -q` passes. (AC-2, AC-4, AC-5)
- [x] **Task 1.2**: Turn a tool failure into a result. **Do:** in the `tools/call` branch of `handle_message()`, run the tool with printed text sent to stderr, and catch `Exception` and `SystemExit`. Return a normal result with `isError: true` and one line of at most 300 characters: tool name, error type and message, passed through `redact_secrets`. Write one redacted line with the tool name and error type to stderr, with no traceback. An unknown tool keeps its current text and also gets `isError: true`. **Change only:** `agtoosa/mcp/server.py`, `tests/test_mcp.py`. **Leave alone:** `handle_tool_call()` itself, which still raises for code that calls it directly, and tools that already return an `error` field. **Test:** replace one tool with a stand-in that raises an error containing a fake key, one that exits and one that prints; also send `top: "abc"` to the tool that converts it to a number, and compare one successful call with its direct result. **Done when:** `python -m pytest tests/test_mcp.py tests/test_project_graph.py -q` passes. (AC-3, AC-6, AC-7)
- [x] **Task 1.3**: Keep the loop running. **Do:** in `run_stdio()`, answer a line that cannot be parsed, including one nested too deeply (`RecursionError`), with -32700 and a null id. Catch any other `Exception` from a message, answer -32603 with its id when it has one, write one redacted line to stderr, and read the next line. **Change only:** `agtoosa/mcp/server.py`, `tests/test_mcp.py`. **Leave alone:** the 1 MB line limit, which still skips the line without a reply, and stopping when input ends. **Test:** start one real server process with `subprocess`, send every bad request listed in AC-1 followed by `tools/list`, and check that every output line is a JSON-RPC message and the last one holds the tool list. Use a 60 second timeout. **Done when:** `python -m pytest tests/test_mcp.py -q` passes. (AC-1, AC-2, AC-6)

## 4. Dependencies

- None recorded.

## Linked code (suggested)

Suggested by the project graph from this spec's own words. Treat it as a starting point: only files named in Tasks belong to this spec.

- `agtoosa/mcp/server.py`: `listed_tools`, `MCPServer`, `handle_tool_call`
  - Called by: `main` in `agtoosa/cli/main.py`
  - Tests: `test_all_surfaces_return_identical_surface_block` in `tests/test_answer_surface_parity.py`, `test_mcp_server_attestation_tools` in `tests/test_attestation.py`, `test_mcp_read_tools_see_changed_symbol_without_a_build` in `tests/test_auto_refresh.py` and 37 more
- `agtoosa/workflow/auto_refresh.py`: `_process_start_time`, `refresh_for_read`, `_read_failures`
  - Called by: `cmd_graph_query` in `agtoosa/cli/graph_cmd.py`, `cmd_graph_impact` in `agtoosa/cli/graph_cmd.py`, `cmd_budgeted_query` in `agtoosa/cli/graph_cmd.py` and 4 more
  - Tests: `test_live_lock_answers_stale_without_waiting_past_the_limit` in `tests/test_auto_refresh.py`, `test_read_only_and_scan_graphs_never_refresh` in `tests/test_auto_refresh.py`
- `agtoosa/graph/server.py`: `_send_json`, `run_studio_server`, `log_message`
  - Called by: `cmd_graph_view` in `agtoosa/cli/graph_cmd.py`, `_serve` in `agtoosa/cli/scan_cmd.py`
  - Tests: `test_server_agent_enforce_endpoint` in `tests/test_genesis_onboarding.py`, `test_studio_over_a_scan_is_read_only` in `tests/test_scan.py`, `serve` in `tests/test_studio_api.py` and 9 more
- `agtoosa/cli/hook_cmd.py`: `_pre_tool_use`
  - Called by: nothing outside this file
  - Tests: `test_hook_pre_tool_use` in `tests/test_verified_cli_c.py`
- `agtoosa/core/findings.py`: `validate_sarif`, `exit_code`
  - Called by: nothing outside this file
  - Tests: `test_sarif_is_structurally_valid_and_fingerprints_are_stable` in `tests/test_findings_and_verify.py`, `test_unparsable_file_is_unexamined_and_flips_the_result` in `tests/test_findings_and_verify.py`, `test_output_file` in `tests/test_findings_and_verify.py` and 1 more

## Approval

- 2026-12-25: approved by Navid (spec bff2ebdd4c37), recorded by an agent

## Evidence

- 2026-12-25 Task 1.1: `python -m pytest -q tests/test_mcp.py tests/test_project_graph.py` passed (exit 0)
- 2026-12-25 Task 1.2: `python -m pytest -q tests/test_mcp.py tests/test_project_graph.py` passed (exit 0)
- 2026-12-25 Task 1.3: `python -m pytest -q tests/test_mcp.py tests/test_project_graph.py` passed (exit 0)
