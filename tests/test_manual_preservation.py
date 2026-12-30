"""Manual records and configuration survive rebuilds and backed-up migrations (DEV-274 AC-5)."""

import sqlite3

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph import migration
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine


def _seed(db):
    s = GraphStore(db)
    s.insert_batch(
        [Node(id="story:S1", name="S1", node_type=NodeType.STORY, path="s.md", docstring="manual story"),
         Node(id="evidence:E1", name="E1", node_type=NodeType.EVIDENCE, path="e.md"),
         Node(id="func:a.py:f", name="f", node_type=NodeType.FUNCTION, path="a.py")],
        [Edge(source_id="story:S1", target_id="evidence:E1", edge_type=EdgeType.EVIDENCED_BY, provenance="manual")])
    s.set_metadata("user.budget", "42")
    s.set_metadata("parse_failures", "[]")
    return s


def test_clean_rebuild_keeps_manual_records_and_config(tmp_path):
    (tmp_path / "a.py").write_text("def f():\n    pass\n", encoding="utf-8")
    s = _seed(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, s, clean=True)
    assert s.get_node("story:S1")["docstring"] == "manual story"
    assert any(e["edge_type"] == "evidenced_by" for e in s.get_all_edges())
    assert s.get_metadata("user.budget") == "42"


def test_migration_makes_backup_first_and_carries_only_manual_state(tmp_path):
    old, new = tmp_path / "old.db", tmp_path / "new.db"
    _seed(old)
    out = migration.migrate_preserving_manual(old, new)
    backup = sqlite3.connect(out["backup"])
    assert backup.execute("SELECT count(*) FROM nodes").fetchone()[0] == 3  # backup holds everything
    n = GraphStore(new)
    assert n.get_node("story:S1") and n.get_node("evidence:E1") and n.get_node("func:a.py:f") is None
    assert n.get_metadata("user.budget") == "42"
    assert out["carried"] == {"nodes": 2, "edges": 1, "metadata": 1}


def test_migration_refuses_same_file_and_missing_backup_leaves_old_untouched(tmp_path, monkeypatch):
    old = tmp_path / "old.db"
    _seed(old)
    with pytest.raises(ValueError):
        migration.migrate_preserving_manual(old, old)

    def fail(_):
        raise OSError("disk full")
    monkeypatch.setattr(migration, "backup_database", fail)
    with pytest.raises(OSError):
        migration.migrate_preserving_manual(old, tmp_path / "new.db")
    assert not (tmp_path / "new.db").exists()
    assert GraphStore(old).get_node("story:S1")
