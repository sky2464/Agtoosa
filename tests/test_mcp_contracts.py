"""Wire contracts captured before separating the MCP server (DEV-377)."""

import hashlib
import json

from agtoosa.mcp.server import MCPServer


def request(server, method, **params):
    reply = server.handle_message({"jsonrpc": "2.0", "id": 0, "method": method, "params": params})
    assert reply["jsonrpc"] == "2.0" and reply["id"] == 0
    return reply


def test_advertised_catalogue_and_default_order(tmp_path):
    # DEV-377 AC-1
    server = MCPServer(tmp_path)
    default = request(server, "tools/list")["result"]["tools"]
    assert [t["name"] for t in default] == [
        "agtoosa_next_work_order", "agtoosa_search_graph", "agtoosa_get_symbol",
        "agtoosa_query_impact", "agtoosa_get_task_context", "agtoosa_investigate",
        "agtoosa_verify_ship", "agtoosa_ask_project",
    ]
    server.all_tools = True
    tools = request(server, "tools/list")["result"]["tools"]
    assert len({t["name"] for t in tools}) == len(tools) == 35
    # Canonical JSON pins descriptions, ordered names and all nested input schemas.
    digest = hashlib.sha256(json.dumps(tools, sort_keys=True).encode("utf-8")).hexdigest()
    assert digest == "db9003c3b09c3e588b63d3013606e1869be95966c68989c1ccd470b7adad0195"
    server.read_only = True
    assert request(server, "tools/list")["result"]["tools"] == [
        t for t in tools if t["name"] not in server.WRITE_TOOLS
    ]


def test_resources_and_subscription_lifetime(tmp_path, capsys):
    # DEV-377 AC-1
    server = MCPServer(tmp_path, read_only=True)
    stats, review = "agtoosa://graph/stats", "agtoosa://graph/review"
    assert request(server, "resources/list")["result"]["resources"] == [
        {"uri": stats, "name": "Knowledge Graph Stats", "mimeType": "application/json"},
        {"uri": review, "name": "Live Review Verdict", "mimeType": "application/json"},
    ]
    for uri, expected in [(stats, server.store.get_stats().to_dict()),
                          (review, {"error": "disabled: read-only over a scan"}),
                          ("missing", {"error": "Resource not found: missing"})]:
        item, = request(server, "resources/read", uri=uri)["result"]["contents"]
        assert item["uri"] == uri and item["mimeType"] == "application/json"
        assert json.loads(item["text"]) == expected
    request(server, "resources/subscribe", uri=stats)
    server.notify_resource_updated(stats)
    assert json.loads(capsys.readouterr().out) == {
        "jsonrpc": "2.0", "method": "notifications/resources/updated", "params": {"uri": stats}
    }
    request(server, "resources/unsubscribe", uri=stats)
    server.notify_resource_updated(stats)
    assert not capsys.readouterr().out


def test_hidden_invocation_and_scan_policy(tmp_path):
    # DEV-377 AC-2
    server = MCPServer(tmp_path, read_only=True)
    assert request(server, "tools/call", name="agtoosa_list_federated_repos")["result"] == {
        "content": [{"type": "text", "text": "[]"}]
    }
    for name in server.WRITE_TOOLS:
        result = request(server, "tools/call", name=name)["result"]
        assert result["isError"] is True
        assert "read-only" in json.loads(result["content"][0]["text"])["error"]
    invalid = request(server, "tools/call", name="agtoosa_search_graph", arguments=[])
    assert invalid["error"]["code"] == -32602 and "result" not in invalid


def test_investigation_without_evidence_is_not_an_invocation_error(tmp_path):
    # DEV-377 AC-3
    server = MCPServer(tmp_path)
    args = {"question": "missing_name"}
    reply = request(server, "tools/call", name="agtoosa_investigate", arguments=args)["result"]
    assert "isError" not in reply
    text = reply["content"][0]["text"]
    assert text == server.handle_tool_call("agtoosa_investigate", args)
    surface = json.loads(text)["surface"]
    assert surface["coverage"]["level"] == "none" and surface["citations"] == []
    failure = request(server, "tools/call", name="agtoosa_get_symbol",
                      arguments={"symbol": "missing_name"})["result"]
    assert failure["isError"] is True
    assert json.loads(failure["content"][0]["text"]) == {"error": "Symbol 'missing_name' not found"}


def test_all_advertised_tools_have_distinct_domain_handlers(tmp_path):
    # DEV-377 AC-2
    from agtoosa.mcp.registry import HANDLERS

    server = MCPServer(tmp_path)
    assert set(HANDLERS) == {item["name"] for item in server.get_tool_definitions()}
    for name, handler in HANDLERS.items():
        assert handler.__module__.startswith("agtoosa.mcp.tools.")
        assert name == "agtoosa_" + handler.__name__


def test_impact_dispatch_respects_depth_and_flags(tmp_path, monkeypatch):
    # DEV-377 AC-2
    from agtoosa.mcp.tools import graph

    server = MCPServer(tmp_path)

    def impact(store, target, **options):
        assert store is server.store and target == "load_config"
        return options

    monkeypatch.setattr(graph, "compute_impact", impact)
    for depth, expected in [(None, 3), ("bad", 3), ("4", 4), (-1, 1), (30, 5)]:
        args = {"target": "load_config", "depth": depth, "federated": False, "production": True}
        result = request(server, "tools/call", name="agtoosa_query_impact", arguments=args)["result"]
        assert json.loads(result["content"][0]["text"]) == {
            "max_depth": expected, "federated": False, "production": True
        }
