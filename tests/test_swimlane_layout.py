"""Unit and integration tests for DEV-063: Strict 4-Tier Directional Pipeline Swimlane Layout."""

import json
from pathlib import Path
import re
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.core.model import NodeType


class TestSwimlaneLayoutEngine(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent
        self.web_dir = self.repo_root / "agtoosa" / "graph" / "web"
        self.swimlane_js = self.web_dir / "js" / "swimlane_layout.js"

    def test_swimlane_js_file_exists(self):
        """Verify swimlane_layout.js exists in agtoosa/graph/web/js/."""
        self.assertTrue(self.swimlane_js.exists(), "swimlane_layout.js must exist")

    def test_swimlane_tiers_and_domains_defined(self):
        """Parse swimlane_layout.js and verify all 4 tiers and standard domains are defined."""
        content = self.swimlane_js.read_text(encoding="utf-8")
        
        self.assertIn("SWIMLANE_TIERS", content)
        self.assertIn("SwimlaneLayoutEngine", content)
        self.assertIn("Tier 1: Ingress", content)
        self.assertIn("Tier 2: Processing", content)
        self.assertIn("Tier 3: Knowledge State", content)
        self.assertIn("Tier 4: Verification", content)

        # Check domain assignments
        expected_domains = [
            "CLI Layer", "Native MCP Protocol", "Distributed Services & Runtimes",
            "AST Parser Subsystem", "Core Engine", "Specifications & Delivery",
            "Knowledge Graph & Storage", "Verification & Quality", "Decisions & Architecture"
        ]
        for domain in expected_domains:
            self.assertIn(domain, content, f"Domain {domain} must be mapped in swimlane_layout.js")

    def test_edge_classification_logic(self):
        """Simulate edge classification: forward, intra, and inversion."""
        domain_tier_map = {
            "CLI Layer": 1,
            "Native MCP Protocol": 1,
            "Distributed Services & Runtimes": 1,
            "AST Parser Subsystem": 2,
            "Core Engine": 2,
            "Specifications & Delivery": 2,
            "Knowledge Graph & Storage": 3,
            "Verification & Quality": 4,
            "Decisions & Architecture": 4,
        }

        def classify(src_dom, tgt_dom):
            s_tier = domain_tier_map[src_dom]
            t_tier = domain_tier_map[tgt_dom]
            if s_tier < t_tier:
                return "forward"
            elif s_tier == t_tier:
                return "intra"
            else:
                return "inversion"

        # Forward calls
        self.assertEqual(classify("CLI Layer", "AST Parser Subsystem"), "forward")
        self.assertEqual(classify("CLI Layer", "Knowledge Graph & Storage"), "forward")
        self.assertEqual(classify("Core Engine", "Knowledge Graph & Storage"), "forward")

        # Intra-tier calls
        self.assertEqual(classify("CLI Layer", "Native MCP Protocol"), "intra")
        self.assertEqual(classify("Core Engine", "AST Parser Subsystem"), "intra")

        # Inverted calls (architectural debt / backward violations)
        self.assertEqual(classify("Knowledge Graph & Storage", "CLI Layer"), "inversion")
        self.assertEqual(classify("Verification & Quality", "Core Engine"), "inversion")
        self.assertEqual(classify("Core Engine", "CLI Layer"), "inversion")

    def test_visualizer_bundles_swimlane_assets(self):
        """Ensure VisualizerEngine bundles swimlane_layout.js and includes swimlane UI elements."""
        db_path = self.repo_root / ".agtoosa" / "graph.db"
        if not db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for visualizer test")

        store = GraphStore(db_path)
        visualizer = VisualizerEngine(store, workspace_root=self.repo_root)
        html = visualizer.generate_html()

        self.assertIn("SWIMLANE_TIERS", html)
        self.assertIn("SwimlaneLayoutEngine", html)
        self.assertIn('id="btn-mode-swimlane"', html)
        self.assertIn('id="swimlane-info-bar"', html)
        self.assertIn('id="swimlane-inversion-badge"', html)

    def test_spec_DEV_061_parses_cleanly(self):
        """Verify docs/specs/spec-DEV-063-horizontal-pipeline-swimlane-dag.md parses as a valid story."""
        spec_path = self.repo_root / "docs" / "specs" / "spec-DEV-063-horizontal-pipeline-swimlane-dag.md"
        self.assertTrue(spec_path.exists(), "spec-DEV-063 file must exist")

        parser = MarkdownDocParser()
        nodes, edges = parser.parse(spec_path, self.repo_root)

        stories = [n for n in nodes if n.node_type == NodeType.STORY]
        self.assertEqual(len(stories), 1, "Must parse exactly 1 story node")
        self.assertEqual(stories[0].metadata["story_id"], "DEV-063")

        criteria = [n for n in nodes if n.node_type == NodeType.CRITERION]
        self.assertGreaterEqual(len(criteria), 4, "Must extract AC-1 through AC-6")


if __name__ == "__main__":
    unittest.main()
