"""DEV-322 Task 3.1: agtoosa-out bundle with versioned, schema-checked graph.json."""

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph import export as ex
from agtoosa.graph.store import GraphStore


def _store(ws: Path) -> GraphStore:
    (ws / ".agtoosa").mkdir(parents=True, exist_ok=True)
    store = GraphStore(ws / ".agtoosa" / "graph.db")
    ids = ["a1", "a2", "a3", "b1", "b2", "b3"]
    nodes = [Node(id=i, name=i, node_type=NodeType.FUNCTION, path=f"{i[0]}.py") for i in ids]
    pairs = [("a1", "a2"), ("a2", "a3"), ("a3", "a1"), ("b1", "b2"), ("b2", "b3"), ("b3", "b1"), ("a1", "b1")]
    edges = [Edge(source_id=u, target_id=v, edge_type=EdgeType.CALLS) for u, v in pairs]
    store.insert_batch(nodes, edges)
    return store


def test_ac1_bundle_writes_three_files_offline(tmp_path):
    """DEV-322 AC-1"""
    paths = ex.write_bundle(_store(tmp_path), tmp_path)
    folder = tmp_path / "agtoosa-out"
    assert {p.name for p in folder.iterdir()} == set(ex.BUNDLE_FILES)
    html = paths["graph.html"].read_text(encoding="utf-8")
    assert not re.search(r"(?:src|href)\s*=\s*[\"']\s*(?:https?:)?//", html, re.I)
    assert "fetch(\"http" not in html


def test_ac2_graph_json_validates_and_carries_versions(tmp_path):
    """DEV-322 AC-2"""
    from agtoosa import __version__
    paths = ex.write_bundle(_store(tmp_path), tmp_path)
    doc = ex.load_graph_document(paths["graph.json"])
    assert doc["schema_version"] == 1 and doc["agtoosa_version"] == __version__
    assert len(doc["nodes"]) == 6 and len(doc["edges"]) == 7


def test_ac2_reader_refuses_newer_schema_and_invalid_docs(tmp_path):
    """DEV-322 AC-2"""
    paths = ex.write_bundle(_store(tmp_path), tmp_path)
    doc = json.loads(paths["graph.json"].read_text(encoding="utf-8"))
    doc["schema_version"] = 2
    paths["graph.json"].write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ex.BundleSchemaError, match="schema_version 2.*upgrade"):
        ex.load_graph_document(paths["graph.json"])
    doc["schema_version"] = 1
    del doc["nodes"][0]["id"]
    paths["graph.json"].write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ex.BundleSchemaError, match="missing 'id'"):
        ex.load_graph_document(paths["graph.json"])


def test_embedded_schema_matches_checked_in_schema():
    on_disk = json.loads((repo_root / "docs" / "schemas" / "graph.schema.json").read_text(encoding="utf-8"))
    assert ex.EMBEDDED_SCHEMA == on_disk


def test_ac4_deterministic_apart_from_timestamp(tmp_path):
    """DEV-322 AC-4"""
    store = _store(tmp_path)
    first = {k: p.read_bytes() for k, p in ex.write_bundle(store, tmp_path, generated_at="T").items()}
    second = {k: p.read_bytes() for k, p in ex.write_bundle(store, tmp_path, generated_at="T").items()}
    assert first == second


def test_nested_bundle_does_not_hide_unrelated_sources(tmp_path):
    from agtoosa.parser.scanner import scan_workspace_report

    paths = ex.write_bundle(_store(tmp_path), tmp_path, tmp_path / "nested")
    source = paths["graph.html"].with_name("real.py")
    source.write_text("value = 1\n", encoding="utf-8")
    files = set(scan_workspace_report(tmp_path).files)
    assert source in files
    assert files.isdisjoint(paths.values())


def test_ac4_bundle_must_stay_inside_workspace(tmp_path):
    """DEV-322 AC-4"""
    ws = tmp_path / "ws"
    ws.mkdir()
    with pytest.raises(ValueError, match="inside the workspace"):
        ex.write_bundle(_store(ws), ws, tmp_path / "elsewhere")


def test_ac1_cli_bundle_flag(tmp_path, capsys):
    """DEV-322 AC-1"""
    from agtoosa.cli import graph_cmd
    _store(tmp_path)
    args = SimpleNamespace(bundle=True, out="build-out", format="json", output=None)
    assert graph_cmd.cmd_graph_export(args, tmp_path) == 0
    assert (tmp_path / "build-out" / "agtoosa-out" / "graph.json").exists()
