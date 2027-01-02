"""The review saved by the command line reaches the Studio page."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.cli.lifecycle_cmd import cmd_lifecycle_review


class TestPlaybookSync(unittest.TestCase):
    """Verify live status tracking, review metadata persistence, and HTML elements."""

    def test_lifecycle_review_persists_metadata(self):
        """Test that running lifecycle review writes review metadata to store."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / ".agtoosa" / "graph.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            store = GraphStore(db_path)

            # Insert sample node so db is valid
            n1 = Node(id="file:main.py", node_type=NodeType.FILE, name="main.py", path="main.py")
            store.insert_batch([n1], [])

            args = MagicMock()
            args.diff = None
            args.json = False
            args.strict = False

            ret = cmd_lifecycle_review(args, root)
            self.assertEqual(ret, 0)

            # Verify store metadata has been written
            last_review_at = store.get_metadata("last_review_at")
            last_review_verdict = store.get_metadata("last_review_verdict")
            last_review_count = store.get_metadata("last_review_findings_count")

            self.assertIsNotNone(last_review_at, "last_review_at should be persisted")
            self.assertEqual(last_review_verdict, "APPROVED")
            self.assertIsNotNone(last_review_count)

    def test_visualizer_extracts_review_and_index_metadata(self):
        """Test that VisualizerEngine includes review and indexing timestamps in workspaceMetadata."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / ".agtoosa" / "graph.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            store = GraphStore(db_path)

            n1 = Node(id="file:app.py", node_type=NodeType.FILE, name="app.py", path="app.py")
            store.insert_batch([n1], [])
            store.set_metadata("last_review_at", "2026-09-21T01:00:00")
            store.set_metadata("last_review_verdict", "APPROVED")

            vis = VisualizerEngine(store, workspace_root=root)
            data = vis.extract_graph_data()

            ws_meta = data["workspaceMetadata"]
            self.assertEqual(ws_meta["lastReviewAt"], "2026-09-21T01:00:00")
            self.assertEqual(ws_meta["lastReviewVerdict"], "APPROVED")
            self.assertIn("lastIndexedAt", ws_meta)
            self.assertIn("cyclesCount", ws_meta)
            self.assertIn("agentRulesInstalled", ws_meta)

    def test_the_page_has_no_playbook_that_grades_itself(self):
        """DEV-426 AC-2: the overview takes the review from the shared status, not from cycles and a score."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            store = GraphStore(root / ".agtoosa" / "graph.db")
            store.insert_batch([Node(id="file:index.py", node_type=NodeType.FILE, name="index.py", path="index.py")], [])
            html = VisualizerEngine(store, workspace_root=root).generate_html()
            self.assertIn("renderReviewStatus(box, workspaceMetadata.review)", html)
            for gone in ("overview-playbook", "isReviewClean", "Guardrails Operational", "verified clean"):
                self.assertNotIn(gone, html)
