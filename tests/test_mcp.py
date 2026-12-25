"""Tests for native Model Context Protocol (MCP) Server."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

# Ensure repository root is on sys.path if run directly as a script
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.mcp.server import MCPServer


class TestMCPServer(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)
        self.db_path = self.root / ".agtoosa" / "graph.db"
        self.store = GraphStore(self.db_path)

        # Seed test node
        node = Node(
            id="func:compute",
            name="compute",
            node_type=NodeType.FUNCTION,
            path="calc.py",
            start_line=5,
            docstring="Perform calculation"
        )
        self.store.insert_batch([node], [])
        self.server = MCPServer(self.root)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_initialize(self):
        req = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
        resp = self.server.handle_message(req)
        self.assertIsNotNone(resp)
        assert resp is not None
        self.assertEqual(resp["id"], 1)
        self.assertIn("serverInfo", resp["result"])
        self.assertEqual(resp["result"]["serverInfo"]["name"], "agtoosa-mcp")

    def test_tools_list(self):
        req = {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}
        resp = self.server.handle_message(req)
        self.assertIsNotNone(resp)
        assert resp is not None
        tools = resp["result"]["tools"]
        tool_names = [t["name"] for t in tools]
        self.assertIn("agtoosa_search_graph", tool_names)
        self.assertIn("agtoosa_get_symbol", tool_names)
        self.assertIn("agtoosa_query_impact", tool_names)
        self.assertIn("agtoosa_get_task_context", tool_names)
        self.assertIn("agtoosa_verify_ship", tool_names)

    def test_tool_call_search(self):
        req = {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "agtoosa_search_graph",
                "arguments": {"query": "compute"}
            }
        }
        resp = self.server.handle_message(req)
        self.assertIsNotNone(resp)
        assert resp is not None
        content = resp["result"]["content"][0]["text"]
        data = json.loads(content)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["name"], "compute")

    def test_tool_call_get_symbol(self):
        req = {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "agtoosa_get_symbol",
                "arguments": {"symbol": "compute"}
            }
        }
        resp = self.server.handle_message(req)
        self.assertIsNotNone(resp)
        assert resp is not None
        content = resp["result"]["content"][0]["text"]
        data = json.loads(content)
        self.assertEqual(data["node"]["name"], "compute")
        self.assertEqual(data["node"]["docstring"], "Perform calculation")


if __name__ == "__main__":
    unittest.main()


# DEV-315: one bad request cannot stop the MCP server.

def _server(tmp_path):
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    store.insert_batch([Node(id="func:compute", name="compute", node_type=NodeType.FUNCTION,
                             path="calc.py", start_line=5, docstring="Perform calculation")], [])
    return MCPServer(tmp_path)


def test_bad_shapes_get_the_right_error(tmp_path):
    # DEV-315 AC-2 AC-5
    server = _server(tmp_path)
    cases = [
        ({"id": 1}, -32600),
        ({"id": 2, "method": 7}, -32600),
        ({"id": 3, "method": "tools/list", "params": None}, -32602),
        ({"id": 4, "method": "tools/list", "params": [1]}, -32602),
        ({"id": 5, "method": "tools/call", "params": {}}, -32602),
        ({"id": 6, "method": "tools/call", "params": {"name": "agtoosa_search_graph", "arguments": None}}, -32602),
        ({"id": 7, "method": "tools/call", "params": {"name": "agtoosa_search_graph", "arguments": [1]}}, -32602),
    ]
    for msg, code in cases:
        reply = server.handle_message(msg)
        assert reply["error"]["code"] == code, msg
        assert reply["id"] == msg["id"]
        quiet = {k: v for k, v in msg.items() if k != "id"}
        assert server.handle_message(quiet) is None, quiet
    for not_object in ([], 5, "x", None):
        reply = server.handle_message(not_object)
        assert reply["error"]["code"] == -32600 and reply["id"] is None


def test_ping_and_missing_arguments(tmp_path):
    # DEV-315 AC-4 AC-7
    server = _server(tmp_path)
    assert server.handle_message({"jsonrpc": "2.0", "id": 9, "method": "ping"}) == {
        "jsonrpc": "2.0", "id": 9, "result": {}}
    assert server.handle_message({"method": "ping"}) is None
    reply = server.handle_message({"id": 10, "method": "tools/call", "params": {"name": "agtoosa_next_work_order"}})
    assert reply["result"]["content"][0]["text"] == server.handle_tool_call("agtoosa_next_work_order", {})
    search = server.handle_message({"id": 11, "method": "tools/call",
                                    "params": {"name": "agtoosa_search_graph", "arguments": {"query": "compute"}}})
    assert search["result"] == {"content": [{"type": "text",
                                             "text": server.handle_tool_call("agtoosa_search_graph", {"query": "compute"})}]}
    assert "isError" not in reply["result"]


def test_tool_failures_become_results(tmp_path, capsys):
    # DEV-315 AC-3 AC-6
    server = _server(tmp_path)
    fake_key = "ghp_" + "A" * 36
    original = server.handle_tool_call

    def stand_in(name, args):
        if name == "boom":
            raise RuntimeError(f"bad thing token={fake_key}\nTraceback line")
        if name == "leave":
            raise SystemExit(3)
        if name == "chatty":
            print("noise on stdout")
            return "quiet"
        return original(name, args)

    server.handle_tool_call = stand_in
    boom = server.handle_message({"id": 1, "method": "tools/call", "params": {"name": "boom"}})["result"]
    text = boom["content"][0]["text"]
    assert boom["isError"] is True and "boom" in text and "RuntimeError" in text
    assert fake_key not in text and "\n" not in text and len(text) <= 300
    leave = server.handle_message({"id": 2, "method": "tools/call", "params": {"name": "leave"}})["result"]
    assert leave["isError"] is True and "SystemExit" in leave["content"][0]["text"]
    chatty = server.handle_message({"id": 3, "method": "tools/call", "params": {"name": "chatty"}})["result"]
    assert chatty == {"content": [{"type": "text", "text": "quiet"}]}
    unknown = server.handle_message({"id": 4, "method": "tools/call", "params": {"name": "nope"}})["result"]
    assert unknown["isError"] is True and "Unknown tool: nope" in unknown["content"][0]["text"]
    server.handle_tool_call = original
    wrong = server.handle_message({"id": 5, "method": "tools/call",
                                   "params": {"name": "agtoosa_curvature_audit", "arguments": {"top": "abc"}}})
    assert wrong["result"]["isError"] is True
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "noise on stdout" in captured.err and "boom" in captured.err
    assert fake_key not in captured.err and "Traceback" not in captured.err


def test_real_process_survives_every_bad_request(tmp_path):
    # DEV-315 AC-1 AC-2 AC-6
    import subprocess
    _server(tmp_path)
    script = (
        "import sys; sys.path.insert(0, sys.argv[2])\n"
        "from pathlib import Path\n"
        "from agtoosa.mcp.server import MCPServer\n"
        "s = MCPServer(Path(sys.argv[1]))\n"
        "real = s.handle_tool_call\n"
        "def fake(name, args):\n"
        "    if name == 'boom': raise ValueError('x')\n"
        "    if name == 'leave': sys.exit(2)\n"
        "    if name == 'chatty': print('hello'); return 'ok'\n"
        "    return real(name, args)\n"
        "s.handle_tool_call = fake\n"
        "s.run_stdio()\n"
    )
    bad = [
        "this is not json",
        "[1, 2]",
        "42",
        "[" * 200000 + "]" * 200000,
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": None}),
        json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                    "params": {"name": "agtoosa_search_graph", "arguments": None}}),
        json.dumps({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                    "params": {"name": "agtoosa_curvature_audit", "arguments": {"top": "abc"}}}),
        json.dumps({"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "unknown_tool"}}),
        json.dumps({"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "boom"}}),
        json.dumps({"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "leave"}}),
        json.dumps({"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "chatty"}}),
        json.dumps({"jsonrpc": "2.0", "id": 99, "method": "tools/list"}),
    ]
    proc = subprocess.run([sys.executable, "-c", script, str(tmp_path), str(repo_root)],
                          input="\n".join(bad) + "\n", capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert all(r.get("jsonrpc") == "2.0" for r in replies)
    assert [r["error"]["code"] for r in replies[:4]] == [-32700, -32600, -32600, -32700]
    assert all(r["id"] is None for r in replies[:4])
    assert replies[4]["error"]["code"] == -32602 and replies[5]["error"]["code"] == -32602
    assert all(r["result"].get("isError") for r in replies[6:10])
    assert replies[10]["result"]["content"][0]["text"] == "ok"
    assert replies[-1]["id"] == 99 and replies[-1]["result"]["tools"]
