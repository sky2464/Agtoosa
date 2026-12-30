"""Regression tests for defects reproduced by the Ag2sa research (2026-09-14)."""

import tempfile
import unittest
from pathlib import Path

from agtoosa.benchmark.harness import BenchmarkHarness
from agtoosa.core.lifecycle import LifecycleEngine
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.query import resolve_node
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine


def _calls(store):
    return sorted((e["source_id"], e["target_id"]) for e in store.get_all_edges() if e["edge_type"] == "calls")


class TestShipProof(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.store = GraphStore(self.root / ".agtoosa/graph.db")

    def tearDown(self):
        self._tmp.cleanup()

    def _story(self, sid="DEMO", task=None, evidence=False, status=None):
        meta = {"status": status} if status else {}
        nodes = [
            Node(f"story:{sid}", sid, NodeType.STORY, "spec.md", metadata=meta),
            Node(f"criterion:{sid}:AC1", "AC1", NodeType.CRITERION, "spec.md"),
        ]
        edges = [Edge(f"story:{sid}", f"criterion:{sid}:AC1", EdgeType.DEFINES)]
        if task is not None:
            nodes.append(Node(f"task:{sid}:T1", "T1", NodeType.TASK, "spec.md", metadata={"completed": task}))
            edges.append(Edge(f"story:{sid}", f"task:{sid}:T1", EdgeType.CONTAINS))
        if evidence:
            nodes.append(Node("func:t:test_it", "test_it", NodeType.FUNCTION, "tests/test_x.py"))
            edges.append(Edge("func:t:test_it", f"criterion:{sid}:AC1", EdgeType.VERIFIES))
        self.store.insert_batch(nodes, edges)

    def test_story_without_tasks_cannot_ship(self):
        self._story(task=None)
        ok, reasons = LifecycleEngine(self.store, self.root).verify_ship_proof("DEMO")
        self.assertFalse(ok)
        self.assertTrue(any("no tasks" in r for r in reasons))

    def test_done_status_without_task_list_can_ship(self):
        self._story(task=None, status="✅ Done")
        ok, _ = LifecycleEngine(self.store, self.root).verify_ship_proof("DEMO")
        self.assertTrue(ok)

    def test_planned_status_without_task_list_cannot_ship(self):
        self._story(task=None, status="Planned")
        ok, _ = LifecycleEngine(self.store, self.root).verify_ship_proof("DEMO")
        self.assertFalse(ok)

    def test_completed_task_ships_without_evidence_by_default(self):
        self._story(task=True)
        ok, _ = LifecycleEngine(self.store, self.root).verify_ship_proof("DEMO")
        self.assertTrue(ok)

    def test_require_evidence_blocks_unlinked_story(self):
        self._story(task=True)
        ok, reasons = LifecycleEngine(self.store, self.root).verify_ship_proof("DEMO", require_evidence=True)
        self.assertFalse(ok)
        self.assertTrue(any("no test or evidence" in r for r in reasons))

    def test_require_evidence_passes_with_verifying_test(self):
        self._story(task=True, evidence=True)
        ok, _ = LifecycleEngine(self.store, self.root).verify_ship_proof("DEMO", require_evidence=True)
        self.assertTrue(ok)

    def test_ambiguous_story_name_is_not_guessed(self):
        self.store.insert_batch([
            Node("func:a:shared", "shared", NodeType.FUNCTION, "a.py"),
            Node("func:b:shared", "shared", NodeType.FUNCTION, "b.py"),
        ], [])
        ok, reasons = LifecycleEngine(self.store, self.root).verify_ship_proof("shared")
        self.assertFalse(ok)
        self.assertTrue(any("ambiguous" in r for r in reasons))


class TestResolveNodeStrict(unittest.TestCase):
    def test_strict_resolution_refuses_ambiguity(self):
        with tempfile.TemporaryDirectory() as d:
            store = GraphStore(Path(d) / "graph.db")
            store.insert_batch([
                Node("func:a:shared", "shared", NodeType.FUNCTION, "a.py"),
                Node("func:b:shared", "shared", NodeType.FUNCTION, "b.py"),
            ], [])
            self.assertIsNotNone(resolve_node(store, "shared"))
            self.assertIsNone(resolve_node(store, "shared", allow_ambiguous=False))


class TestIncrementalEqualsClean(unittest.TestCase):
    def test_callee_only_edit_keeps_incoming_call(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "callee.py").write_text("def target():\n    return 1\n", encoding="utf-8")
            (root / "caller.py").write_text("from callee import target\n\ndef caller():\n    return target()\n", encoding="utf-8")
            store = GraphStore(root / ".agtoosa/graph.db")
            engine = ParserEngine()
            engine.index_workspace(root, store)
            before = _calls(store)
            self.assertTrue(before)
            (root / "callee.py").write_text("def target():\n    return 2\n", encoding="utf-8")
            engine.index_workspace(root, store)
            incremental = _calls(store)
            engine.index_workspace(root, store, clean=True)
            self.assertEqual(incremental, _calls(store))
            self.assertEqual(incremental, before)

    def test_deleted_callee_leaves_no_dangling_resolved_call(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "callee.py").write_text("def target():\n    return 1\n", encoding="utf-8")
            (root / "caller.py").write_text("from callee import target\n\ndef caller():\n    return target()\n", encoding="utf-8")
            store = GraphStore(root / ".agtoosa/graph.db")
            engine = ParserEngine()
            engine.index_workspace(root, store)
            (root / "callee.py").unlink()
            engine.index_workspace(root, store)
            incremental = _calls(store)
            engine.index_workspace(root, store, clean=True)
            self.assertEqual(incremental, _calls(store))


class TestBenchmarkFailures(unittest.TestCase):
    def test_all_failing_invocations_are_not_reported_completed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            store = GraphStore(root / ".agtoosa/graph.db")

            def boom():
                raise ValueError("fixture failure")

            result = BenchmarkHarness(store, root).run_benchmark(
                {"id": "fixture:boom", "name": "boom", "path": "fixture.py"},
                iterations=3, warmup=1, callable_override=boom,
            )
            self.assertEqual(result.status, "failed")
            self.assertIn("fixture failure", result.skip_reason)
            self.assertEqual(result.metadata["failed_invocations"], 3)

    def test_working_callable_still_completes(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            store = GraphStore(root / ".agtoosa/graph.db")
            result = BenchmarkHarness(store, root).run_benchmark(
                {"id": "fixture:ok", "name": "ok", "path": "fixture.py"},
                iterations=3, warmup=1, callable_override=lambda: 1,
            )
            self.assertEqual(result.status, "completed")
            self.assertEqual(result.metadata["failed_invocations"], 0)


if __name__ == "__main__":
    unittest.main()
