"""Unit and integration tests for DEV-070: Hierarchical Semantic Zoom & Subsystem Drilldown Engine."""

from pathlib import Path
import tempfile
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine


class TestSemanticZoomEngine(unittest.TestCase):
    def test_visualizer_bundles_lod_assets(self):
        """Ensure VisualizerEngine bundles lod_engine.js and includes breadcrumb / LOD UI elements."""
        with tempfile.TemporaryDirectory() as tmp:
            store = GraphStore(Path(tmp) / "graph.db")
            html = VisualizerEngine(store, workspace_root=Path(tmp)).generate_html()

        self.assertIn("class LODEngine", html)
        self.assertIn('id="lod-breadcrumb-bar"', html)
        self.assertIn('id="lod-level-badge"', html)
        self.assertIn('id="crumb-root"', html)


if __name__ == "__main__":
    unittest.main()
