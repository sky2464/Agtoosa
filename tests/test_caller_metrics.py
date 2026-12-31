"""Regression tests for graph caller metrics."""

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.caller_metrics import __benchmark_args__, caller_names, caller_risk
from agtoosa.graph.store import GraphStore


def test_distinct_callers_by_identity(tmp_path):
    # DEV-368 AC-1
    store = GraphStore(tmp_path / "graph.db")
    store.insert_batch(
        [
            Node("target", "target", NodeType.FUNCTION, "app.py"),
            Node("owner", "app.py", NodeType.FILE, "app.py"),
            Node("test", "check", NodeType.FUNCTION, "test_app.py"),
            Node("a", "run", NodeType.FUNCTION, "a.py"),
            Node("b", "run", NodeType.FUNCTION, "b.py"),
        ],
        [
            Edge("owner", "target", EdgeType.CONTAINS),
            Edge("test", "target", EdgeType.VERIFIES),
            Edge("target", "test", EdgeType.CALLS),
            Edge("a", "target", EdgeType.CALLS),
            Edge("a", "target", EdgeType.CALLS, provenance="inferred"),
            Edge("b", "target", EdgeType.CALLS),
        ],
    )
    with store._get_connection() as conn:
        assert caller_names(conn, "target") == ["run", "run"]
        assert caller_names(conn, "missing") == []


def test_no_calls_for_contained_symbol(tmp_path):
    # DEV-368 AC-2
    store = GraphStore(tmp_path / "graph.db")
    store.insert_batch(
        [Node("owner", "Widget", NodeType.CLASS, "app.py"),
         Node("method", "draw", NodeType.FUNCTION, "app.py")],
        [Edge("owner", "method", EdgeType.CONTAINS)],
    )
    with store._get_connection() as conn:
        assert caller_names(conn, "method") == []


def test_risk_uses_distinct_caller_count():
    # DEV-368 AC-2
    assert caller_risk(0) == "LOW"
    assert caller_risk(1) == "MODERATE"
    assert caller_risk(*__benchmark_args__["caller_risk"]) == "HIGH"
    assert caller_risk(10) == "CRITICAL"
