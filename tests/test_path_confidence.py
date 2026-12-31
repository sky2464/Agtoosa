"""DEV-320 AC-3: path confidence is the weakest hop; ties go to the strongest bottleneck."""

import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from contextlib import redirect_stdout
import io

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import Node, Edge, NodeType, EdgeType, edge_confidence, EDGE_CONFIDENCE_WEIGHTS
from agtoosa.graph.store import GraphStore
from agtoosa.graph.query import find_path


def _node(nid):
    return Node(id=nid, name=nid, node_type=NodeType.FUNCTION, path="m.py")


class TestPathConfidence(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = GraphStore(Path(self.tmp.name) / "g.db")
        # Two shortest paths A->B->D (extracted, ambiguous) and A->C->D (inferred, extracted),
        # plus a longer all-extracted path A->E->F->D that must not win (BFS depth first).
        nodes = [_node(x) for x in "ABCDEF"]
        edges = [
            Edge(source_id="A", target_id="B", edge_type=EdgeType.CALLS, provenance="extracted"),
            Edge(source_id="B", target_id="D", edge_type=EdgeType.CALLS, provenance="ambiguous"),
            Edge(source_id="A", target_id="C", edge_type=EdgeType.CALLS, provenance="inferred"),
            Edge(source_id="C", target_id="D", edge_type=EdgeType.CALLS, provenance="extracted"),
            Edge(source_id="A", target_id="E", edge_type=EdgeType.CALLS, provenance="extracted"),
            Edge(source_id="E", target_id="F", edge_type=EdgeType.CALLS, provenance="extracted"),
            Edge(source_id="F", target_id="D", edge_type=EdgeType.CALLS, provenance="extracted"),
        ]
        self.store.insert_batch(nodes, edges)

    def tearDown(self):
        self.tmp.cleanup()

    def test_converging_paths_tie_on_shared_weak_hop(self):
        # DEV-359 AC-4
        from unittest.mock import patch
        from agtoosa.cli import graph_cmd

        edges = [
            Edge(source_id=s, target_id=t, edge_type=EdgeType.CALLS, provenance=p)
            for s, t, p in [
                ("S", "A", "inferred"), ("A", "C", "extracted"),
                ("S", "B", "extracted"), ("B", "C", "extracted"),
                ("C", "S", "extracted"), ("C", "T", "ambiguous"),
            ]
        ]
        for reverse in (False, True):
            db = Path(self.tmp.name) / f"tie-{reverse}.db"
            store = GraphStore(db)
            store.insert_batch([_node(x) for x in "SABCT"], edges[::-1] if reverse else edges)
            self.assertIsNone(find_path(store, "S", "T", max_depth=2))
            steps = find_path(store, "S", "T", max_depth=3)
            self.assertEqual([s["node"]["id"] for s in steps], list("SACT"))
            buf = io.StringIO()
            args = SimpleNamespace(source="S", target="T", json=True)
            with patch.object(graph_cmd, "get_default_db_path", return_value=db), redirect_stdout(buf):
                self.assertEqual(graph_cmd.cmd_graph_path(args, db.parent), 0)
            result = json.loads(buf.getvalue())
            self.assertEqual([s["id"] for s in result["steps"]], list("SACT"))
            self.assertEqual(result["confidence"], 0.3)
            self.assertEqual(result["weakest_hop"], steps[-1]["edge"])
            store.insert_batch([], [Edge(source_id="S", target_id="T", edge_type=EdgeType.CALLS,
                                         provenance="ambiguous")])
            self.assertEqual(len(find_path(store, "S", "T")), 2)

    def test_weight_table(self):
        self.assertEqual(EDGE_CONFIDENCE_WEIGHTS["extracted"], 1.0)
        self.assertEqual(edge_confidence("INFERRED"), 0.6)
        self.assertEqual(edge_confidence("ambiguous"), 0.3)

    def test_weakest_hop_and_bottleneck_tie_break(self):
        res = find_path(self.store, "A", "D", with_confidence=True)
        ids = [s["node"]["id"] for s in res["steps"]]
        self.assertEqual(ids, ["A", "C", "D"])  # min 0.6 beats min 0.3
        self.assertEqual(res["confidence"], 0.6)
        self.assertEqual(res["weakest_hop"]["source"], "A")
        self.assertEqual(res["weakest_hop"]["target"], "C")
        self.assertEqual(res["confidence"], min(s["edge"]["confidence"] for s in res["steps"][1:]))

    def test_plain_call_still_returns_steps(self):
        steps = find_path(self.store, "A", "D")
        self.assertIsInstance(steps, list)
        self.assertEqual(len(steps), 3)

    def test_no_path(self):
        self.assertIsNone(find_path(self.store, "D", "A", with_confidence=True))

    def test_cli_json(self):
        from agtoosa.cli import graph_cmd
        ws = Path(self.tmp.name)
        orig = graph_cmd.get_default_db_path
        graph_cmd.get_default_db_path = lambda root: ws / "g.db"
        try:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = graph_cmd.cmd_graph_path(SimpleNamespace(source="A", target="D", json=True), ws)
        finally:
            graph_cmd.get_default_db_path = orig
        self.assertEqual(rc, 0)
        data = json.loads(buf.getvalue())
        self.assertEqual(data["confidence"], 0.6)
        self.assertEqual(data["weakest_hop"]["target"], "C")


if __name__ == "__main__":
    unittest.main()


def test_dev320_ac6_changed_tier2_modules_do_not_import_tier1():
    """DEV-320 AC-6: the new code keeps Tier 2 free of cli/mcp imports."""
    import re
    for rel in ("agtoosa/graph/community.py", "agtoosa/graph/query.py", "agtoosa/parser/grammar_adapters.py",
                "agtoosa/parser/polyglot_parser.py", "agtoosa/parser/js_ts_parser.py",
                "agtoosa/parser/python_parser.py"):
        text = (repo_root / rel).read_text(encoding="utf-8")
        assert not re.search(r"^\s*(from|import)\s+agtoosa\.(cli|mcp)\b", text, re.M), rel
