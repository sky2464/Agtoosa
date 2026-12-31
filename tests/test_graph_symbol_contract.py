"""The editor consumes the graph symbols JSON contract."""

import json
from argparse import Namespace

import pytest

from agtoosa.cli.graph_cmd import cmd_graph_symbols, get_default_db_path
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.store import GraphStore


@pytest.mark.parametrize("count,risk", [
    (0, "LOW"), (1, "MODERATE"), (4, "MODERATE"),
    (5, "HIGH"), (9, "HIGH"), (10, "CRITICAL"),
])
def test_symbol_contract(tmp_path, capsys, count, risk):
    # DEV-368 AC-3
    store = GraphStore(get_default_db_path(tmp_path))
    nodes = [
        Node("file", "app.py", NodeType.FILE, "app.py"),
        Node("target", "Widget", NodeType.CLASS, "app.py", 2, 7, "Widget docs\nMore"),
        Node("test", "check", NodeType.FUNCTION, "test_app.py"),
    ]
    edges = [
        Edge("file", "target", EdgeType.CONTAINS),
        Edge("test", "target", EdgeType.VERIFIES),
    ]
    for i in reversed(range(count)):
        name = f"caller{i}"
        nodes.append(Node(name, name, NodeType.FUNCTION, "other.py"))
        edges.extend([Edge(name, "target", EdgeType.CALLS)] * 2)
    store.insert_batch(nodes, edges)
    assert cmd_graph_symbols(Namespace(file="app.py", json=True), tmp_path) == 0
    assert json.loads(capsys.readouterr().out) == [{
        "id": "target", "name": "Widget", "type": "class", "path": "app.py",
        "start_line": 2, "end_line": 7, "docstring": "Widget docs",
        "caller_count": count, "risk": risk,
        "top_callers": [f"caller{i}" for i in range(min(5, count))],
    }]


def test_missing_graph_is_not_an_empty_result(tmp_path, capsys):
    # DEV-368 AC-3
    args = Namespace(file="missing.py", json=True)
    assert cmd_graph_symbols(args, tmp_path) == 1
    assert "Knowledge graph not found" in capsys.readouterr().out
    GraphStore(get_default_db_path(tmp_path))
    assert cmd_graph_symbols(args, tmp_path) == 0
    assert json.loads(capsys.readouterr().out) == []
