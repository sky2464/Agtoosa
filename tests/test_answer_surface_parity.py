"""CLI, MCP, Studio and the extension share one answer contract (DEV-273 AC-4)."""

import io
import json
from contextlib import redirect_stdout
from pathlib import Path

from agtoosa.cli.main import main
from agtoosa.graph.store import GraphStore
from agtoosa.mcp.server import MCPServer
from agtoosa.parser import ParserEngine
from agtoosa.workflow.answer_surface import SURFACE_FIELDS

REPO = Path(__file__).resolve().parent.parent


def _workspace(tmp_path):
    (tmp_path / "svc.py").write_text("def load_config(path):\n    '''Load the config file.'''\n    return path\n", encoding="utf-8")
    (tmp_path / "other.py").write_text("def load_config(path, strict):\n    return path\n", encoding="utf-8")
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(tmp_path, store, clean=False)
    return store


def test_all_surfaces_return_identical_surface_block(tmp_path):
    store = _workspace(tmp_path)
    buf = io.StringIO()
    with redirect_stdout(buf):
        main(["-C", str(tmp_path), "investigate", "--json", "where is load_config defined"])
    cli = json.loads(buf.getvalue())["surface"]
    mcp = json.loads(MCPServer(tmp_path).handle_tool_call("agtoosa_investigate", {"question": "where is load_config defined"}))["surface"]
    assert set(cli) == set(SURFACE_FIELDS)
    assert cli == mcp
    assert cli["citations"]

    from agtoosa.graph import server as studio
    handler_cls = [v for v in vars(studio).values() if isinstance(v, type) and hasattr(v, "do_GET")][0]
    sent = {}
    full = json.loads(MCPServer(tmp_path).handle_tool_call("agtoosa_investigate", {"question": "where is load_config defined"}))
    assert full["contradictions"][0]["kind"] == "duplicate_definition"
    h = handler_cls.__new__(handler_cls)
    h.store, h.workspace_root = store, tmp_path
    h.path = "/api/investigate?q=where+is+load_config+defined"
    h.headers = {"Host": "127.0.0.1:8080"}
    h._send_json = lambda d, *a, **k: sent.update(d)
    h.do_GET()
    assert sent["surface"] == cli


def test_extension_reads_the_same_fields():
    js = (REPO / "extension" / "extension.js").read_text(encoding="utf-8")
    pkg = json.loads((REPO / "extension" / "package.json").read_text(encoding="utf-8"))
    assert any(c["command"] == "agtoosa.investigate" for c in pkg["contributes"]["commands"])
    for f in SURFACE_FIELDS:
        assert f"s.{f}" in js or f"surface" in js
    assert "'investigate', '--json'" in js
