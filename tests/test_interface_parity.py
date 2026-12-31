"""Exercise equivalent user requests through the real interface adapters."""

import io
import json
import shutil
import subprocess
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from urllib.parse import urlencode

import pytest

from agtoosa.cli.main import main
from agtoosa.core.model import Node, NodeType
from agtoosa.graph.server import StudioHTTPHandler
from agtoosa.graph.store import GraphStore
from agtoosa.mcp.server import MCPServer


@pytest.fixture
def indexed(tmp_path):
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    node = Node(id="func:service.py:normalize_price", name="normalize_price",
                node_type=NodeType.FUNCTION, path="service.py", start_line=1)
    store.publish_atomic_snapshot("price-snapshot", [node], [], {})
    return tmp_path


def investigate(root, question):
    stdout, stderr = io.StringIO(), io.StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        code = main(["-C", str(root), "investigate", "--json", question])
    return {"match": "investigate --json", "code": code,
            "stdout": stdout.getvalue(), "stderr": stderr.getvalue()}


@pytest.mark.parametrize(("question", "status", "code"), [
    ("normalize_price", "grounded", 0),
    ("whollyabsentidentifier", "unknown", 1),
])
def test_investigation_payload_including_missing_evidence(indexed, question, status, code):
    # DEV-377 AC-3
    reply = investigate(indexed, question)
    assert reply["code"] == code
    cli = json.loads(reply["stdout"])
    assert cli["status"] == status
    assert bool(cli["surface"]["citations"]) == (status == "grounded")

    server = MCPServer(indexed)
    wire = server.handle_message({
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "agtoosa_investigate", "arguments": {"question": question}},
    })["result"]
    assert "isError" not in wire
    assert json.loads(wire["content"][0]["text"]) == cli

    handler = StudioHTTPHandler.__new__(StudioHTTPHandler)
    handler.store, handler.workspace_root = server.store, indexed
    handler.path = "/api/investigate?" + urlencode({"q": question})
    handler.headers = {"Host": "127.0.0.1:8080"}
    sent = []
    handler._send_json = sent.append
    handler.do_GET()
    assert sent == [cli]


def editor_message(reply):
    """Replay the CLI outcome through the extension's registered investigation command."""
    node = shutil.which("node")
    if not node:
        pytest.skip("the extension harness requires Node")
    case = {"command": "agtoosa.investigate", "file": "service.py", "line": 0,
            "lineText": "def normalize_price(value):", "replies": [reply]}
    result = subprocess.run([node, str(Path(__file__).with_name("extension_stub.js")), json.dumps(case)],
                            capture_output=True, check=True, encoding="utf-8", timeout=30)
    editor = json.loads(result.stdout)
    calls = [c for c in editor["calls"] if "investigate" in c["args"]]
    assert len(calls) == 1 and "--json" in calls[0]["args"]
    return editor["shown"][-1]["text"]


def test_editor_renders_the_cli_surface(indexed):
    # DEV-377 AC-3
    reply = investigate(indexed, "normalize_price")
    surface = json.loads(reply["stdout"])["surface"]
    assert editor_message(reply).splitlines() == [
        f"snapshot: {surface['snapshot']}", f"freshness: {surface['freshness']}",
        f"coverage: {surface['coverage']['level']}",
        *[f"  - {citation}" for citation in surface["citations"]],
    ]


def test_editor_surfaces_cli_failure_without_inventing_a_result(tmp_path):
    # DEV-377 AC-3
    reply = investigate(tmp_path, "normalize_price")
    assert reply["code"] == 3 and "No graph found" in reply["stderr"]
    assert editor_message(reply) == reply["stderr"]
