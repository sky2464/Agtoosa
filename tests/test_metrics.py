"""Tests for graph metrics, PageRank, cycle detection, and health scorecard."""

import sys
import tempfile
import unittest
from pathlib import Path

# Ensure repository root is on sys.path
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.graph.store import GraphStore
from agtoosa.graph.metrics import MetricsEngine


class TestMetrics(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.db"
        self.store = GraphStore(self.db_path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_acyclic_graph_metrics(self):
        # Acyclic pipeline: A -> B -> C
        nodes = [
            Node(id="func:a", name="func_a", node_type=NodeType.FUNCTION, path="a.py"),
            Node(id="func:b", name="func_b", node_type=NodeType.FUNCTION, path="b.py"),
            Node(id="func:c", name="func_c", node_type=NodeType.FUNCTION, path="c.py")
        ]
        edges = [
            Edge(source_id="func:a", target_id="func:b", edge_type=EdgeType.CALLS),
            Edge(source_id="func:b", target_id="func:c", edge_type=EdgeType.CALLS)
        ]
        self.store.insert_batch(nodes, edges)

        engine = MetricsEngine(self.store)
        report = engine.compute_all()

        self.assertEqual(report["stats"]["total_nodes"], 3)
        self.assertEqual(report["stats"]["total_edges"], 2)
        self.assertEqual(len(report["cycles"]), 0)

        # PageRank: C should have highest rank because A -> B -> C
        top_hub = report["top_hubs"][0]
        self.assertEqual(top_hub["name"], "func_c")

        # Health scorecard
        self.assertIn(report["health_scorecard"]["grade"], ("A", "A+", "B"))

        # Spectral and curvature invariants
        self.assertIn("spectral", report)
        self.assertIn("curvature", report)
        self.assertIn("algebraic_connectivity", report["spectral"])
        self.assertIn("cheeger_conductance", report["spectral"])
        self.assertIn("von_neumann_entropy", report["spectral"])
        self.assertIn("bottleneck_count", report["curvature"])

        # Output formatting includes spectral invariants
        text_out = engine.format_text(report)
        self.assertIn("Algebraic Connectivity", text_out)
        self.assertIn("Von Neumann Graph Entropy", text_out)

        md_out = engine.format_markdown(report)
        self.assertIn("Spectral & Geometric Invariants", md_out)

    def test_cycle_detection(self):
        # Circular chain: Module1 -> Module2 -> Module3 -> Module1
        nodes = [
            Node(id="file:m1.py", name="m1.py", node_type=NodeType.FILE, path="m1.py"),
            Node(id="file:m2.py", name="m2.py", node_type=NodeType.FILE, path="m2.py"),
            Node(id="file:m3.py", name="m3.py", node_type=NodeType.FILE, path="m3.py")
        ]
        edges = [
            Edge(source_id="file:m1.py", target_id="file:m2.py", edge_type=EdgeType.IMPORTS),
            Edge(source_id="file:m2.py", target_id="file:m3.py", edge_type=EdgeType.IMPORTS),
            Edge(source_id="file:m3.py", target_id="file:m1.py", edge_type=EdgeType.IMPORTS)
        ]
        self.store.insert_batch(nodes, edges)

        engine = MetricsEngine(self.store)
        report = engine.compute_all()

        self.assertGreaterEqual(len(report["cycles"]), 1)
        cycle_names = [item["name"] for item in report["cycles"][0]]
        self.assertIn("m1.py", cycle_names)
        self.assertIn("m2.py", cycle_names)
        self.assertIn("m3.py", cycle_names)

        # Warning generated in health scorecard
        self.assertTrue(any("circular dependency" in w.lower() for w in report["health_scorecard"]["warnings"]))

    def test_report_formatting(self):
        nodes = [
            Node(id="func:main", name="main", node_type=NodeType.FUNCTION, path="app.py")
        ]
        self.store.insert_batch(nodes, [])

        engine = MetricsEngine(self.store)
        report = engine.compute_all()

        text_out = engine.format_text(report)
        self.assertIn("AgToosa Architecture Health", text_out)
        self.assertIn("Total Nodes: 1", text_out)

        md_out = engine.format_markdown(report)
        self.assertIn("# AgToosa Architecture Health", md_out)
        self.assertIn("| **Total Entities** | 1 |", md_out)

    def test_health_scorecard_grade_a_plus_and_test_verification(self):
        # 6 code nodes
        nodes = [
            Node(id=f"func:app.py:f{i}", name=f"f{i}", node_type=NodeType.FUNCTION, path="app.py")
            for i in range(6)
        ]
        # Test node verifying code nodes f0, f1, f2, f3, f4 (5/6 = 83% >= 80% verification)
        test_node = Node(id="func:tests/test_app.py:test_f0", name="test_f0", node_type=NodeType.FUNCTION, path="tests/test_app.py")
        nodes.append(test_node)

        edges = [
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f0", edge_type=EdgeType.VERIFIES),
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f1", edge_type=EdgeType.CALLS),
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f2", edge_type=EdgeType.VERIFIES),
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f3", edge_type=EdgeType.CALLS),
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f4", edge_type=EdgeType.VERIFIES),
            Edge(source_id="func:app.py:f0", target_id="func:app.py:f5", edge_type=EdgeType.CALLS),
        ]
        self.store.insert_batch(nodes, edges)

        engine = MetricsEngine(self.store)
        report = engine.compute_all()
        health = report["health_scorecard"]

        self.assertEqual(health["grade"], "A+")
        self.assertEqual(health["score"], 100)
        self.assertEqual(health["isolated_count"], 0)
        self.assertGreaterEqual(health["verified_units_ratio"], 0.80)
        self.assertEqual(len(health["warnings"]), 0)
        self.assertIn("ai_context_cut_pct", health)

    def test_health_scorecard_calibrated_deductions_for_low_coverage(self):
        # 6 code nodes with only 2 verified (33% verification -> DEV-059 deduction -20)
        nodes = [
            Node(id=f"func:app.py:f{i}", name=f"f{i}", node_type=NodeType.FUNCTION, path="app.py")
            for i in range(6)
        ]
        test_node = Node(id="func:tests/test_app.py:test_f0", name="test_f0", node_type=NodeType.FUNCTION, path="tests/test_app.py")
        nodes.append(test_node)

        edges = [
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f0", edge_type=EdgeType.VERIFIES),
            Edge(source_id="func:tests/test_app.py:test_f0", target_id="func:app.py:f1", edge_type=EdgeType.CALLS),
            Edge(source_id="func:app.py:f0", target_id="func:app.py:f2", edge_type=EdgeType.CALLS),
            Edge(source_id="func:app.py:f1", target_id="func:app.py:f3", edge_type=EdgeType.CALLS),
            Edge(source_id="func:app.py:f2", target_id="func:app.py:f4", edge_type=EdgeType.CALLS),
            Edge(source_id="func:app.py:f3", target_id="func:app.py:f5", edge_type=EdgeType.CALLS),
        ]
        self.store.insert_batch(nodes, edges)

        engine = MetricsEngine(self.store)
        report = engine.compute_all()
        health = report["health_scorecard"]

        # 33% verified: -20 deduction -> Score: 80, Grade: B
        self.assertEqual(health["score"], 80)
        self.assertEqual(health["grade"], "B")
        self.assertTrue(any("test verification" in w.lower() for w in health["warnings"]))

    def _scorecard_with_verified(self, verified: int, total: int = 10):
        nodes = [
            Node(id=f"func:app.py:f{i}", name=f"f{i}", node_type=NodeType.FUNCTION, path="app.py")
            for i in range(total)
        ]
        nodes.append(Node(id="func:tests/test_app.py:test_all", name="test_all", node_type=NodeType.FUNCTION, path="tests/test_app.py"))
        edges = [
            Edge(source_id="func:tests/test_app.py:test_all", target_id=f"func:app.py:f{i}", edge_type=EdgeType.VERIFIES)
            for i in range(verified)
        ]
        edges += [
            Edge(source_id="func:app.py:f0", target_id=f"func:app.py:f{i}", edge_type=EdgeType.CALLS)
            for i in range(verified, total)
        ]
        self.store.insert_batch(nodes, edges)
        return MetricsEngine(self.store).compute_all()["health_scorecard"]

    def test_verified_ratio_below_80_percent_band_is_deducted(self):
        # DEV-272 AC-5
        health = self._scorecard_with_verified(7)
        self.assertEqual(health["verified_units_ratio"], 0.70)
        self.assertEqual(health["score"], 95)
        self.assertTrue(any("Minor test verification gap" in w for w in health["warnings"]))

    def test_verified_ratio_at_or_above_80_percent_band_has_no_deduction(self):
        # DEV-272 AC-5
        health = self._scorecard_with_verified(8)
        self.assertEqual(health["verified_units_ratio"], 0.80)
        self.assertEqual(health["score"], 100)
        self.assertEqual(health["grade"], "A+")
        self.assertFalse(any("verification" in w.lower() for w in health["warnings"]))

    def test_the_reasons_for_the_grade_add_up_to_what_is_missing(self):
        # DEV-428 AC-4
        loop = [Node(id=f"func:loop.py:g{i}", name=f"g{i}", node_type=NodeType.FUNCTION, path="loop.py") for i in range(2)]
        self.store.insert_batch(loop, [Edge(source_id=loop[i].id, target_id=loop[1 - i].id, edge_type=EdgeType.IMPORTS) for i in range(2)])
        self.store.insert_batch([Node(id="func:alone.py:h", name="h", node_type=NodeType.FUNCTION, path="alone.py")], [])
        health = self._scorecard_with_verified(3)
        self.assertEqual(len(health["deductions"]), 3, health["deductions"])
        self.assertEqual(sum(d["points"] for d in health["deductions"]), 100 - health["score"])
        self.assertTrue(all(d["reason"] and d["fix"] for d in health["deductions"]))

    def test_health_scorecard_counts_only_unreferenced_executable_files(self):
        nodes = [
            Node(id="file:README.md", name="README.md", node_type=NodeType.DOC, path="README.md"),
            Node(id="file:install.sh", name="install.sh", node_type=NodeType.FILE, path="install.sh"),
            Node(id="file:scripts/check.py", name="check.py", node_type=NodeType.FILE, path="scripts/check.py"),
            Node(id="file:orphan.py", name="orphan.py", node_type=NodeType.FILE, path="orphan.py"),
        ]
        edges = [
            Edge(source_id="file:README.md", target_id="file:install.sh", edge_type=EdgeType.REFERENCES),
            Edge(source_id="file:README.md", target_id="file:scripts/check.py", edge_type=EdgeType.REFERENCES),
        ]
        self.store.insert_batch(nodes, edges)

        report = MetricsEngine(self.store).compute_all()
        health = report["health_scorecard"]

        self.assertEqual(health["isolated_count"], 1)
        self.assertEqual(health["score"], 98)
        self.assertEqual(health["grade"], "A+")
        self.assertTrue(any("disconnected/isolated" in w.lower() for w in health["warnings"]))

    def test_metadata_persistence_and_delta_tracking(self):
        self.assertIsNone(self.store.get_metadata("baseline_health_score"))
        self.store.set_metadata("baseline_health_score", "90")
        self.assertEqual(self.store.get_metadata("baseline_health_score"), "90")


if __name__ == "__main__":
    unittest.main()
