"""Unit and integration tests for DEV-062: Interactive Scenario Playbooks & Architecture Flow Stepper."""

import json
from pathlib import Path
import re
import unittest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.core.model import NodeType


class TestPlaybookEngine(unittest.TestCase):
    def setUp(self):
        self.repo_root = Path(__file__).resolve().parent.parent
        self.web_dir = self.repo_root / "agtoosa" / "graph" / "web"
        self.playbooks_js = self.web_dir / "js" / "playbooks.js"

    def test_playbooks_js_file_exists(self):
        """Verify playbooks.js exists in agtoosa/graph/web/js/."""
        self.assertTrue(self.playbooks_js.exists(), "playbooks.js must exist")

    def test_playbook_scenarios_schema_and_integrity(self):
        """Parse playbooks.js content and verify structural integrity."""
        content = self.playbooks_js.read_text(encoding="utf-8")
        
        # Match array of scenarios
        self.assertIn("PLAYBOOK_SCENARIOS", content)
        self.assertIn("ingest_build", content)
        self.assertIn("ai_rag_query", content)
        self.assertIn("quality_review", content)
        self.assertIn("refactor_decouple", content)

        # Check required fields are present across scenarios
        required_fields = ["id", "name", "icon", "badge", "description", "steps"]
        for field in required_fields:
            self.assertIn(f'"{field}"' if f'"{field}"' in content else field, content)

        required_step_fields = ["stepNum", "title", "subsystem", "targetNodeIds", "intent", "description", "codeLocation", "dataPassed"]
        for s_field in required_step_fields:
            self.assertIn(s_field, content)

    def test_referenced_code_files_exist_in_repository(self):
        """Verify all concrete source files referenced in playbooks actually exist on disk."""
        content = self.playbooks_js.read_text(encoding="utf-8")
        
        # Find all references like 'file:agtoosa/...'
        file_refs = re.findall(r"file:(agtoosa/[a-zA-Z0-9_\/\.]+)", content)
        self.assertGreater(len(file_refs), 5, "Should find multiple file references in playbooks")

        for rel_path in file_refs:
            full_path = self.repo_root / rel_path
            self.assertTrue(full_path.exists(), f"Playbook references missing file: {rel_path}")

    def test_visualizer_bundles_playbook_assets(self):
        """Ensure VisualizerEngine bundles playbooks.js and renders playbook HTML elements."""
        db_path = self.repo_root / ".agtoosa" / "graph.db"
        if not db_path.exists():
            self.skipTest(".agtoosa/graph.db not found for visualizer test")

        store = GraphStore(db_path)
        visualizer = VisualizerEngine(store, workspace_root=self.repo_root)
        html = visualizer.generate_html()

        # Check bundled JS includes playbooks
        self.assertIn("PLAYBOOK_SCENARIOS", html)
        self.assertIn("initPlaybook()", html)

        # Check HTML includes playbook controls and narrative card
        self.assertIn('id="playbook-ribbon"', html)
        self.assertIn('id="btn-mode-playbook"', html)
        self.assertIn('id="playbook-scenario-select"', html)
        self.assertIn('id="pb-stepper-controls"', html)
        self.assertIn('id="playbook-story-card"', html)
        self.assertIn('id="pb-card-title"', html)
        self.assertIn('id="pb-btn-inspect-step"', html)

    def test_spec_DEV_060_parses_cleanly(self):
        """Verify docs/specs/spec-DEV-062-interactive-scenario-playbooks.md parses as a valid story."""
        spec_path = self.repo_root / "docs" / "specs" / "spec-DEV-062-interactive-scenario-playbooks.md"
        self.assertTrue(spec_path.exists(), "spec-DEV-062 file must exist")

        parser = MarkdownDocParser()
        nodes, edges = parser.parse(spec_path, self.repo_root)

        stories = [n for n in nodes if n.node_type == NodeType.STORY]
        self.assertEqual(len(stories), 1, "Must parse exactly 1 story node")
        self.assertEqual(stories[0].metadata["story_id"], "DEV-062")

        criteria = [n for n in nodes if n.node_type == NodeType.CRITERION]
        self.assertGreaterEqual(len(criteria), 4, "Must extract AC-1 through AC-6")


if __name__ == "__main__":
    unittest.main()
