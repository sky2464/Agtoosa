"""Unit and integration tests for DEV-071: Feature & User Story Slice Lens."""

import contextlib
import io
from pathlib import Path
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.slice_engine import FeatureSliceExtractor
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.core.model import NodeType


class TestFeatureSliceLens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Other tests can leave a stub .agtoosa/graph.db in the repo root, so
        # always index the real repository before checking slices.
        from agtoosa.cli.main import main

        repo_root = Path(__file__).resolve().parent.parent
        with contextlib.redirect_stdout(io.StringIO()):
            main(["build", str(repo_root)])

    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent
        self.db_path = self.repo_root / ".agtoosa" / "graph.db"
        self.slice_engine_py = self.repo_root / "agtoosa" / "graph" / "slice_engine.py"
        self.feature_lens_js = self.repo_root / "agtoosa" / "graph" / "web" / "js" / "feature_lens.js"

    def test_feature_lens_files_exist(self):
        """Verify slice_engine.py and feature_lens.js exist."""
        self.assertTrue(self.slice_engine_py.exists(), "slice_engine.py must exist")
        self.assertTrue(self.feature_lens_js.exists(), "feature_lens.js must exist")

    def test_feature_slice_extraction_dev_001(self):
        """Verify vertical slice extraction for DEV-001 isolates story, criteria, code, and tests."""
        if not self.db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for slice test")

        store = GraphStore(self.db_path)
        extractor = FeatureSliceExtractor(store, workspace_root=self.repo_root)
        sl = extractor.extract_slice("DEV-001")

        self.assertIsNotNone(sl, "Slice for DEV-001 must not be None")
        self.assertEqual(sl["story_id"], "DEV-001")
        self.assertGreaterEqual(len(sl["criteria"]), 4, "Must extract at least 4 criteria")
        self.assertGreaterEqual(len(sl["tasks"]), 5, "Must extract assigned tasks")
        self.assertGreater(len(sl["impl_nodes"]), 0, "Must extract implementation units")
        self.assertGreater(len(sl["nodes"]), 0, "Must extract slice nodes")
        self.assertGreater(len(sl["edges"]), 0, "Must extract slice edges")

        # Significant noise reduction (> 90%)
        total_graph_nodes = store.get_stats().total_nodes
        self.assertLess(len(sl["nodes"]), total_graph_nodes * 0.1, "Slice must isolate < 10% of total nodes")

    def test_feature_slice_extraction_dev_061(self):
        """Verify vertical slice extraction for DEV-063 includes swimlane assets and tests."""
        if not self.db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for slice test")

        store = GraphStore(self.db_path)
        sl = store.extract_feature_slice("DEV-063", workspace_root=self.repo_root)

        self.assertIsNotNone(sl, "Slice for DEV-063 must exist")
        self.assertEqual(sl["story_id"], "DEV-063")

        # Check for swimlane implementation or test file in slice
        slice_paths = {n.get("path") for n in sl["nodes"] if n.get("path")}
        self.assertTrue(
            any("swimlane" in p for p in slice_paths),
            "Slice must contain swimlane implementation or test files"
        )

        # Verification status check
        ver_status = sl["verification_status"]
        self.assertIn(sl["story"]["id"], ver_status)

    def test_context_pack_generation(self):
        """Verify Markdown context pack formatting for Cursor / Claude prompt injection."""
        if not self.db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for slice test")

        store = GraphStore(self.db_path)
        extractor = FeatureSliceExtractor(store, workspace_root=self.repo_root)
        sl = extractor.extract_slice("DEV-001")
        self.assertIsNotNone(sl)

        prompt_pack = extractor.generate_context_pack(sl)
        self.assertIn("# Feature Context Pack: DEV-001", prompt_pack)
        self.assertIn("Acceptance Criteria (EARS Specifications)", prompt_pack)
        self.assertIn("Concrete Code Units", prompt_pack)
        self.assertIn("Automated Verification Suites", prompt_pack)

    def test_shared_kernel_detection(self):
        """Verify detection of shared kernel hubs across multiple stories."""
        if not self.db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for slice test")

        store = GraphStore(self.db_path)
        extractor = FeatureSliceExtractor(store, workspace_root=self.repo_root)
        shared = extractor.detect_shared_kernels(["DEV-001", "DEV-063"])

        self.assertIn("shared_nodes", shared)
        self.assertIn("stories_analyzed", shared)
        self.assertEqual(shared["stories_analyzed"], ["DEV-001", "DEV-063"])

    def test_visualizer_bundles_feature_lens(self):
        """Ensure VisualizerEngine bundles feature_lens.js, dropdown, and serialized slices."""
        if not self.db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for visualizer test")

        store = GraphStore(self.db_path)
        visualizer = VisualizerEngine(store, workspace_root=self.repo_root)
        html = visualizer.generate_html()

        self.assertIn("class FeatureLensEngine", html)
        self.assertIn('id="feature-lens-select"', html)
        self.assertIn('id="slice-info-bar"', html)
        self.assertIn('id="btn-export-slice-pack"', html)
        self.assertIn('"featureSlices":', html)

    def test_spec_DEV_063_parses_cleanly(self):
        """Verify docs/specs/spec-DEV-071-feature-story-slice-lens.md parses as a valid story."""
        spec_path = self.repo_root / "docs" / "specs" / "spec-DEV-071-feature-story-slice-lens.md"
        self.assertTrue(spec_path.exists(), "spec-DEV-071 file must exist")

        parser = MarkdownDocParser()
        nodes, edges = parser.parse(spec_path, self.repo_root)

        stories = [n for n in nodes if n.node_type == NodeType.STORY]
        self.assertEqual(len(stories), 1, "Must parse exactly 1 story node")
        self.assertEqual(stories[0].metadata["story_id"], "DEV-071")

        criteria = [n for n in nodes if n.node_type == NodeType.CRITERION]
        self.assertGreaterEqual(len(criteria), 4, "Must extract AC-1 through AC-5")


if __name__ == "__main__":
    unittest.main()
