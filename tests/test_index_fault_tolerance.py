"""DEV-066: failed extraction keeps the published snapshot; incremental equals clean."""

import json
from pathlib import Path

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.python_parser import PythonASTParser


def _snapshot(store: GraphStore):
    nodes = sorted(n["id"] for n in store.get_all_nodes())
    edges = sorted((e["source_id"], e["edge_type"], e["target_id"]) for e in store.get_all_edges())
    return nodes, edges


def _index(root: Path, db: Path, clean=False) -> GraphStore:
    store = GraphStore(db)
    ParserEngine().index_workspace(root, store, clean=clean)
    return store


def test_failed_extraction_retains_old_function_and_is_not_marked_current(tmp_path, monkeypatch):
    (tmp_path / "m.py").write_text("def old_fn():\n    return 1\n", encoding="utf-8")
    store = _index(tmp_path, tmp_path / "g.db")
    old_hash = store.get_fingerprints()["m.py"]
    assert store.get_node("func:m.py:old_fn")

    (tmp_path / "m.py").write_text("def new_fn():\n    return 2\n", encoding="utf-8")
    real = PythonASTParser.parse

    def boom(self, path, root):
        raise RuntimeError("injected extraction failure")

    monkeypatch.setattr(PythonASTParser, "parse", boom)
    ParserEngine().index_workspace(tmp_path, store)

    assert store.get_node("func:m.py:old_fn"), "previous publication must survive"
    assert store.get_node("func:m.py:new_fn") is None
    assert store.get_fingerprints()["m.py"] == old_hash, "failed file must not look current"
    assert "m.py" in json.loads(store.get_metadata("parse_failures"))

    monkeypatch.setattr(PythonASTParser, "parse", real)
    ParserEngine().index_workspace(tmp_path, store)
    assert store.get_node("func:m.py:new_fn") and store.get_node("func:m.py:old_fn") is None
    assert json.loads(store.get_metadata("parse_failures")) == []


def test_manual_records_survive_incremental_and_clean_rebuild(tmp_path):
    from agtoosa.core.model import Node, NodeType
    (tmp_path / "a.py").write_text("def f():\n    pass\n", encoding="utf-8")
    store = _index(tmp_path, tmp_path / "g.db")
    store.insert_batch([Node(id="story:DEV-1", name="DEV-1", node_type=NodeType.STORY, path="s.md")], [])
    (tmp_path / "a.py").write_text("def g():\n    pass\n", encoding="utf-8")
    ParserEngine().index_workspace(tmp_path, store)
    assert store.get_node("story:DEV-1")
    ParserEngine().index_workspace(tmp_path, store, clean=True)
    assert store.get_node("story:DEV-1")


def test_incremental_equals_clean_after_mutation_sequence(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "a.py").write_text("def a():\n    return b()\n\ndef b():\n    return 1\n", encoding="utf-8")
    (src / "b.py").write_text("from a import a\n\ndef use():\n    return a()\n", encoding="utf-8")
    inc = _index(src, tmp_path / "inc.db")
    steps = [
        lambda: (src / "a.py").write_text("def a():\n    return 2\n\ndef c():\n    pass\n", encoding="utf-8"),
        lambda: (src / "b.py").unlink(),
        lambda: (src / "d.py").write_text("def d():\n    pass\n", encoding="utf-8"),
        lambda: (src / "a.py").rename(src / "a2.py"),
        lambda: (src / "a2.py").write_text("def a():\n    return 3\n", encoding="utf-8"),
    ]
    for i, step in enumerate(steps):
        step()
        ParserEngine().index_workspace(src, inc)
        clean = _index(src, tmp_path / f"clean{i}.db", clean=True)
        assert _snapshot(inc) == _snapshot(clean), f"diverged after step {i}"
