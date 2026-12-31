"""Query budgets for the incremental index and editor symbol list."""

import json
import sqlite3
from argparse import Namespace

import pytest

from agtoosa.cli.graph_cmd import cmd_graph_symbols, get_default_db_path
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine


@pytest.fixture
def queries(monkeypatch):
    statements = []
    connect = sqlite3.connect

    def traced(*args, **kwargs):
        conn = connect(*args, **kwargs)
        conn.set_trace_callback(lambda sql: statements.append(" ".join(sql.lower().split())))
        return conn

    monkeypatch.setattr(sqlite3, "connect", traced)
    return statements


def test_index_dependency_query_budget(tmp_path, queries):
    # DEV-374 AC-2
    files = [tmp_path / f"m{i}.py" for i in range(65)]
    for i, path in enumerate(files):
        path.write_text(f"def fn{i}(): return 1\n", encoding="utf-8")
    store = GraphStore(get_default_db_path(tmp_path))
    engine = ParserEngine()
    engine.index_workspace(tmp_path, store, clean=True, files=files)
    assert not any("join nodes tgt" in q or "from file_fingerprints" in q
                   for q in queries if q.startswith("select"))
    for i, path in enumerate(files[:48]):
        path.write_text(f"def fn{i}(): return 2\n", encoding="utf-8")
    files.pop().unlink()
    queries.clear()
    engine.index_workspace(tmp_path, store, files=files)
    assert sum("join nodes tgt" in q for q in queries) == 1
    assert sum(q.startswith("select id from nodes where path") for q in queries) <= 1
    assert sum(q.startswith("delete from file_fingerprints") for q in queries) == 1
    assert len(store.get_fingerprints()) == len(files)
    queries.clear()
    engine.index_workspace(tmp_path, store, files=files)
    assert not any("join nodes tgt" in q for q in queries)


def test_large_symbol_list_uses_chunked_caller_query(tmp_path, queries, capsys):
    # DEV-374 AC-2
    store = GraphStore(get_default_db_path(tmp_path))
    nodes = [Node(str(i), f"fn{i}", NodeType.FUNCTION, "app.py", i + 1) for i in range(825)]
    store.insert_batch(nodes, [Edge("0", str(i), EdgeType.CALLS) for i in range(1, 825)])
    queries.clear()
    assert cmd_graph_symbols(Namespace(file="app.py", json=True), tmp_path) == 0
    symbols = json.loads(capsys.readouterr().out)
    assert len(symbols) == 825 and symbols[0]["caller_count"] == 0
    assert all(s["top_callers"] == ["fn0"] for s in symbols[1:])
    assert 1 <= sum("from edges" in q for q in queries if q.startswith("select")) <= 3


def test_editor_symbols_and_callers_share_snapshot(tmp_path, monkeypatch, capsys):
    # DEV-374 AC-2
    from agtoosa.cli import graph_cmd

    store = GraphStore(get_default_db_path(tmp_path))
    store.insert_batch([Node("target", "target", NodeType.FUNCTION, "app.py"),
                        Node("src", "before", NodeType.FUNCTION, "src.py")],
                       [Edge("src", "target", EdgeType.CALLS)])
    original = graph_cmd.caller_names_batch

    def refresh_then_read(conn, ids):
        with store._get_connection() as writer:
            writer.execute("UPDATE nodes SET name = 'after' WHERE id = 'src'")
        return original(conn, ids)

    monkeypatch.setattr(graph_cmd, "caller_names_batch", refresh_then_read)
    assert cmd_graph_symbols(Namespace(file="app.py", json=True), tmp_path) == 0
    assert json.loads(capsys.readouterr().out)[0]["top_callers"] == ["before"]
    assert store.get_node("src")["name"] == "after"
