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


@pytest.mark.parametrize(("tool", "argument"), [
    ("caption_request", "path"),
    ("caption_submit", "request_id"),
    ("sync_federation", "repo_name"),
    ("get_symbol", "symbol"),
    ("query_impact", "target"),
    ("submodular_context", "target"),
])
def test_handled_failures_are_redacted_tool_results(tmp_path, tool, argument):
    # DEV-372 AC-2
    secret = "ghp_" + "A" * 36
    result = call(MCPServer(tmp_path), "agtoosa_" + tool, **{argument: secret})
    assert result["isError"] is True
    text = result["content"][0]["text"]
    assert json.loads(text)["error"] and secret not in text


def test_read_only_denial_is_not_a_success(tmp_path):
    # DEV-372 AC-2
    result = call(MCPServer(tmp_path, read_only=True), "agtoosa_sync_federation")
    assert result["isError"] is True
    assert "read-only" in json.loads(result["content"][0]["text"])["error"]


def test_protocol_recovers_after_handled_and_unhandled_failures(tmp_path, monkeypatch, capsys):
    # DEV-372 AC-3
    server = MCPServer(tmp_path)
    secret = "ghp_" + "B" * 36

    def broken_search(*args, **kwargs):
        raise RuntimeError(f"unexpected token={secret}")

    def request(number, name, **arguments):
        line = json.dumps({"jsonrpc": "2.0", "id": number, "method": "tools/call",
                           "params": {"name": name, "arguments": arguments}})
        reply = server._answer_line(line)
        assert reply["id"] == number and "error" not in reply
        assert secret not in json.dumps(reply)
        return reply["result"]

    denied = request(1, "agtoosa_caption_submit", request_id=secret)
    assert denied["isError"] is True
    assert "caption request" in json.loads(denied["content"][0]["text"])["error"]
    with monkeypatch.context() as patch:
        patch.setattr(server.store, "query_fts", broken_search)
        failed = request(2, "agtoosa_search_graph", query="example")
        assert failed["isError"] is True
        assert "RuntimeError" in failed["content"][0]["text"]
    assert secret not in capsys.readouterr().err
    assert request(3, "agtoosa_search_graph", query="absent") == {
        "content": [{"type": "text", "text": "[]"}]
    }
    synced = request(4, "agtoosa_sync_federation")
    assert "isError" not in synced
    assert json.loads(synced["content"][0]["text"]) == {"synced_count": 0, "repositories": []}
