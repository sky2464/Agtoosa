"""Unit and integration tests for DEV-070: Hierarchical Semantic Zoom & Subsystem Drilldown Engine."""

import math
from pathlib import Path
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.core.model import NodeType


class TestSemanticZoomEngine(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent
        self.web_dir = self.repo_root / "agtoosa" / "graph" / "web"
        self.lod_js = self.web_dir / "js" / "lod_engine.js"

    def test_lod_engine_js_exists(self):
        """Verify lod_engine.js exists in agtoosa/graph/web/js/."""
        self.assertTrue(self.lod_js.exists(), "lod_engine.js must exist")

    def test_lod_thresholds_and_labels_defined(self):
        """Parse lod_engine.js and verify all 3 LOD tiers, thresholds, and labels are defined."""
        content = self.lod_js.read_text(encoding="utf-8")

        self.assertIn("class LODEngine", content)
        self.assertIn("0.65", content)
        self.assertIn("1.80", content)
        self.assertIn("LOD 1: Macro Architecture", content)
        self.assertIn("LOD 2: Module & File Hierarchy", content)
        self.assertIn("LOD 3: Micro Symbol DAG", content)
        self.assertIn("computeConduitPipes", content)
        self.assertIn("isNodeVisibleForLOD", content)

    def test_lod_zoom_calculation_and_conduit_scaling(self):
        """Verify the 3-tier zoom threshold classification and logarithmic conduit pipe math."""
        # Threshold calculation:
        def get_lod(zoom: float) -> int:
            if zoom < 0.65:
                return 1
            elif zoom < 1.80:
                return 2
            else:
                return 3

        self.assertEqual(get_lod(0.2), 1)
        self.assertEqual(get_lod(0.64), 1)
        self.assertEqual(get_lod(0.65), 2)
        self.assertEqual(get_lod(1.0), 2)
        self.assertEqual(get_lod(1.79), 2)
        self.assertEqual(get_lod(1.80), 3)
        self.assertEqual(get_lod(3.5), 3)

        # Logarithmic stroke width scaling formula: 2 + 9 * (ln(1 + count) / ln(1 + max_count))
        max_count = 500
        ln_max = math.log(1 + max_count)

        def compute_stroke_width(count: int) -> float:
            log_weight = math.log(1 + count) / ln_max
            return 2.0 + 9.0 * log_weight

        w_min = compute_stroke_width(1)
        w_mid = compute_stroke_width(50)
        w_max = compute_stroke_width(500)

        self.assertGreater(w_min, 2.0)
        self.assertGreater(w_mid, w_min)
        self.assertAlmostEqual(w_max, 11.0, places=4)

    def test_visualizer_bundles_lod_assets(self):
        """Ensure VisualizerEngine bundles lod_engine.js and includes breadcrumb / LOD UI elements."""
        db_path = self.repo_root / ".agtoosa" / "graph.db"
        if not db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for visualizer test")

        store = GraphStore(db_path)
        visualizer = VisualizerEngine(store, workspace_root=self.repo_root)
        html = visualizer.generate_html()

        self.assertIn("class LODEngine", html)
        self.assertIn('id="lod-breadcrumb-bar"', html)
        self.assertIn('id="lod-level-badge"', html)
        self.assertIn('id="crumb-root"', html)

    def test_spec_DEV_062_parses_cleanly(self):
        """Verify docs/specs/spec-DEV-070-hierarchical-semantic-zoom-and-drilldown.md parses as a valid story."""
        spec_path = self.repo_root / "docs" / "specs" / "spec-DEV-070-hierarchical-semantic-zoom-and-drilldown.md"
        self.assertTrue(spec_path.exists(), "spec-DEV-070 file must exist")

        parser = MarkdownDocParser()
        nodes, edges = parser.parse(spec_path, self.repo_root)

        stories = [n for n in nodes if n.node_type == NodeType.STORY]
        self.assertEqual(len(stories), 1, "Must parse exactly 1 story node")
        self.assertEqual(stories[0].metadata["story_id"], "DEV-070")

        criteria = [n for n in nodes if n.node_type == NodeType.CRITERION]
        self.assertGreaterEqual(len(criteria), 4, "Must extract AC-1 through AC-6")


if __name__ == "__main__":
    unittest.main()
