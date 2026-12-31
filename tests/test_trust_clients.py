"""Graph trust through the public CLI, MCP, Studio and editor entry points."""

import json
from pathlib import Path
import shutil
import subprocess

import pytest

from agtoosa.cli.main import main
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.mcp.server import MCPServer
from agtoosa.parser import ParserEngine

NODE = shutil.which("node")


def test_cli_mcp_equivalence(tmp_path, capsys):
    # DEV-386 AC-1
    def cli():
        assert main(["-C", str(tmp_path), "graph", "trust", "--json"]) == 0
        return json.loads(capsys.readouterr().out)

    assert cli()["status"] == "missing"
    assert not (tmp_path / ".agtoosa/graph.db").exists()
    server = MCPServer(tmp_path)

    def request(method, **params):
        return server.handle_message({"jsonrpc": "2.0", "id": 1, "method": method,
                                      "params": params})["result"]

    template = request("resources/templates/list")["resourceTemplates"][0]
    uri = template["uriTemplate"].format(report="trust")
    assert uri == "agtoosa://graph/trust"

    def check(status):
        payload = request("resources/read", uri=uri)["contents"][0]
        data = json.loads(payload["text"])
        assert data == cli()
        assert data["version"] == 1 and data["status"] == status

    check("missing")
    source = tmp_path / "one.py"
    source.write_text("def one(): return 1\n")
    ParserEngine().index_workspace(tmp_path, server.store)
    check("complete")
    source.write_text("def one(): return 100\n")
    check("stale")
    server.read_only = True
    check("stale")
    stats = request("resources/read", uri="agtoosa://graph/stats")["contents"][0]
    assert json.loads(stats["text"]) == server.store.get_stats().to_dict()


@pytest.mark.skipif(not NODE, reason="Node required for client stubs")
def test_studio_and_editor(tmp_path):
    # DEV-386 AC-2
    root = tmp_path / "project"
    server = MCPServer(root)
    source = root / "example.py"
    source.write_text("def run(): pass\n")
    ParserEngine().index_workspace(root, server.store)
    source.write_text("def run(): return 2\n")
    view = VisualizerEngine(server.store, root)
    page = tmp_path / "studio.html"
    page.write_text(view.generate_html(), encoding="utf-8")
    scenario = tmp_path / "scenario.js"
    scenario.write_text('document.getElementById("ov-graph-trust").textContent')

    def run(stub, *args):
        return json.loads(subprocess.check_output(
            [NODE, Path(__file__).with_name(stub), *args], timeout=60))

    line = run("studio_dom_stub.js", page, scenario)
    assert "Freshness: stale" in line and "agtoosa graph build" in line
    assert VisualizerEngine(server.store).extract_graph_data()["graphTrust"] is None
    assert "Graph trust unavailable" in page.read_text(encoding="utf-8")

    def editor(data):
        reply = {"match": "graph trust --json", "stdout": json.dumps(data)}
        options = {"file": source.name, "line": 0, "lineText": "", "replies": [reply],
                   "command": "agtoosa.graphTrust"}
        return run("extension_stub.js", json.dumps(options))["shown"][-1]

    warning = editor(view.extract_graph_data()["graphTrust"])
    assert warning["kind"] == "warning" and "Freshness: stale" in warning["text"]
    assert "agtoosa graph build" in warning["text"]
    assert "unavailable" in editor({"version": 2})["text"]
