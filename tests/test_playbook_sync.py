"""Automated test suite for reactive 3-Step Playbook and Autopilot status synchronization."""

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

    def test_html_contains_playbook_infrastructure(self):
        """Test that generated HTML includes the IDs and elements for dynamic playbook and collapse banner."""
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / ".agtoosa" / "graph.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            store = GraphStore(db_path)

            n1 = Node(id="file:index.py", node_type=NodeType.FILE, name="index.py", path="index.py")
            store.insert_batch([n1], [])

            vis = VisualizerEngine(store, workspace_root=root)
            html = vis.generate_html()

            # Verify playbook IDs
            self.assertIn('id="overview-playbook-section"', html)
            self.assertIn('id="overview-playbook-toggle-btn"', html)
            self.assertIn('id="overview-playbook-collapsed-banner"', html)
            self.assertIn('id="overview-playbook-grid"', html)
            self.assertIn('id="playbook-card-1"', html)
            self.assertIn('id="playbook-card-2"', html)
            self.assertIn('id="playbook-card-3"', html)
            self.assertIn('updatePlaybookStatus', html)
            self.assertIn('step-completed', html)
