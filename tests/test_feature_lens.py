"""Unit and integration tests for DEV-071: Feature & User Story Slice Lens."""

import contextlib
import io
from pathlib import Path
import shutil
import tempfile
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.slice_engine import FeatureSliceExtractor
from agtoosa.graph.visualizer import VisualizerEngine


class TestFeatureSliceLens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # DEV-376 AC-2: index only disposable inputs, never the checkout or its graph.
        from agtoosa.cli.main import main

        fixture = tempfile.TemporaryDirectory()
        cls.addClassCleanup(fixture.cleanup)
        cls.repo_root = Path(fixture.name).resolve()
        cls.db_path = cls.repo_root / ".agtoosa" / "graph.db"
        source = Path(__file__).resolve().parents[1]
        for name in ("docs/specs/spec-DEV-001-native-graph.md",
                     "docs/specs/spec-DEV-063-horizontal-pipeline-swimlane-dag.md",
                     "agtoosa/core/model.py", "tests/test_swimlane_layout.py"):
            target = cls.repo_root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
        # Keep the slice-size assertion meaningful without indexing the whole repository.
        (cls.repo_root / "unrelated.py").write_text(
            "".join(f"def unrelated_{i}(): return {i}\n" for i in range(1500)), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            code = main(["-C", str(cls.repo_root), "graph", "build"])
        if code != 0 or not cls.db_path.is_file():
            raise AssertionError("Failed to index the feature-lens fixture")

    def test_missing_story_in_isolated_graph(self):
        # DEV-376 AC-2
        store = GraphStore(self.db_path)
        self.assertIsNone(store.extract_feature_slice("DEV-999", workspace_root=self.repo_root))
        self.assertIsNone(store.get_node("file:agtoosa/cli/main.py"))

    def test_feature_slice_extraction_dev_001(self):
        """Verify vertical slice extraction for DEV-001 isolates story, criteria, code, and tests."""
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

    def test_feature_slice_extraction_dev_063(self):
        """Verify vertical slice extraction for DEV-063 includes swimlane assets and tests."""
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
        store = GraphStore(self.db_path)
        extractor = FeatureSliceExtractor(store, workspace_root=self.repo_root)
        shared = extractor.detect_shared_kernels(["DEV-001", "DEV-063"])

        self.assertIn("shared_nodes", shared)
        self.assertIn("stories_analyzed", shared)
        self.assertEqual(shared["stories_analyzed"], ["DEV-001", "DEV-063"])

    def test_visualizer_bundles_feature_lens(self):
        """Ensure VisualizerEngine bundles feature_lens.js, dropdown, and serialized slices."""
        with tempfile.TemporaryDirectory() as tmp:
            store = GraphStore(Path(tmp) / "graph.db")
            html = VisualizerEngine(store, workspace_root=Path(tmp)).generate_html()

        self.assertIn("class FeatureLensEngine", html)
        self.assertIn('id="feature-lens-select"', html)
        self.assertIn('id="slice-info-bar"', html)
        self.assertIn('id="btn-export-slice-pack"', html)
        self.assertIn('"featureSlices":', html)


if __name__ == "__main__":
    unittest.main()
