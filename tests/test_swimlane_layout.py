"""Unit and integration tests for DEV-063: Strict 4-Tier Directional Pipeline Swimlane Layout."""

from pathlib import Path
import tempfile
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine


class TestSwimlaneLayoutEngine(unittest.TestCase):
    def test_visualizer_bundles_swimlane_assets(self):
        """Ensure VisualizerEngine bundles swimlane_layout.js and includes swimlane UI elements."""
        with tempfile.TemporaryDirectory() as tmp:
            store = GraphStore(Path(tmp) / "graph.db")
            html = VisualizerEngine(store, workspace_root=Path(tmp)).generate_html()

        self.assertIn("SWIMLANE_TIERS", html)
        self.assertIn("SwimlaneLayoutEngine", html)
        self.assertIn('id="btn-mode-swimlane"', html)
        self.assertIn('id="swimlane-info-bar"', html)
        self.assertIn('id="swimlane-inversion-badge"', html)


if __name__ == "__main__":
    unittest.main()
