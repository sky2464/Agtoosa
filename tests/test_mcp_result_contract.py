import json

import pytest

from agtoosa.mcp.results import ToolFailure, tool_result
from agtoosa.mcp.server import MCPServer


def test_same_text_can_be_success_or_failure():
    # DEV-372 AC-1
    failure = ToolFailure.error("Unknown tool: example")
    text = str(failure)
    assert json.loads(failure) == {"error": "Unknown tool: example"}
    success = {"content": [{"type": "text", "text": text}]}
    assert tool_result(text) == success
    assert tool_result(failure) == {**success, "isError": True}


def test_handled_error_redacts_before_json_encoding():
    # DEV-372 AC-2
    secret = "ghp_" + "A" * 36
    result = tool_result(ToolFailure.error(f"cannot sync token={secret}", indent=2))
    assert result["isError"] is True
    message = json.loads(result["content"][0]["text"])["error"]
    assert "cannot sync" in message and secret not in message


def call(server, name, **arguments):
    reply = server.handle_message({"jsonrpc": "2.0", "id": 7, "method": "tools/call",
                                   "params": {"name": name, "arguments": arguments}})
    assert reply["id"] == 7 and "error" not in reply
    return reply["result"]


def test_empty_search_is_a_successful_tool_call(tmp_path):
    # DEV-372 AC-3
    server = MCPServer(tmp_path)
    assert call(server, "agtoosa_search_graph", query="absent") == {
        "content": [{"type": "text", "text": "[]"}]
    }
