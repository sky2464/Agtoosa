"""Automated test suite for Adaptive Onboarding & Genesis Dashboard (DEV-058)."""

from pathlib import Path
import tempfile
import unittest
import urllib.request
import json
import threading

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.graph.server import run_studio_server


class TestGenesisOnboarding(unittest.TestCase):
    """Verify adaptive Genesis Launchpad, dynamic project grounding, and progressive disclosure."""

    def test_genesis_detection_on_documentation_only_workspace(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / ".agtoosa" / "graph.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            store = GraphStore(db_path)

            # Insert 2 doc nodes (reproducing test2 scenario)
            doc1 = Node(id="doc:readme", node_type=NodeType.DOC, name="README.md", path="README.md")
            doc2 = Node(id="doc:specs", node_type=NodeType.DOC, name="specs.md", path="docs/specs.md")
            store.insert_batch([doc1, doc2], [])

            vis = VisualizerEngine(store, workspace_root=root)
            data = vis.extract_graph_data()

            ws_meta = data["workspaceMetadata"]
            self.assertTrue(ws_meta["isGenesis"], "Should be in Genesis state when 0 code files exist")
            self.assertEqual(ws_meta["workspaceName"], root.name)
            self.assertEqual(ws_meta["codeFileCount"], 0)
            self.assertEqual(ws_meta["totalNodeCount"], 2)

            findings = data["plainEnglishFindings"]
            self.assertTrue(len(findings) >= 2)
            finding_ids = [f["id"] for f in findings]
            self.assertIn("genesis_stage", finding_ids)
            self.assertIn("agent_governance", finding_ids)

    def test_generated_html_structure_and_dynamic_grounding(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / ".agtoosa" / "graph.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            store = GraphStore(db_path)

            # Insert 1 doc node
            store.insert_batch([Node(id="doc:guide", node_type=NodeType.DOC, name="guide.md", path="guide.md")], [])

            vis = VisualizerEngine(store, workspace_root=root)
            html = vis.generate_html()

            # Verify presence of Genesis Launchpad elements
            self.assertIn("view-genesis", html)
            self.assertIn("btn-mode-toggle", html)
            self.assertIn("btn-enforce-agents", html)
            self.assertIn("btn-preview-cockpit", html)
            self.assertIn("advanced-tab", html)

            self.assertIn("genesis-findings-list", html)
            self.assertIn("btn-copy-cmd", html)

            # DEV-426 AC-6: no saving or duration that nobody measured
            for claim in ("10x Smarter", "by 70%", "over 70%", "~90%", "Token Savings", "token waste", "1-Second", "in milliseconds", "kpi-ai-cut"):
                self.assertNotIn(claim, html)

            # Verify no hardcoded "39 Stories" or "8 core Agtoosa subsystems"
            self.assertNotIn("39 Stories", html)
            self.assertNotIn("8 core Agtoosa subsystems", html)

            # Verify no hardcoded "+2.4% vs last commit" or static "~74% Saved" (DEV-059)
            self.assertNotIn("+2.4% vs last commit", html)
            self.assertNotIn("~74% Saved", html)
            self.assertIn("kpi-grade-delta", html)

    def test_proof_counts_criteria_that_a_test_cites(self):
        # DEV-426 AC-7
        from agtoosa.core.model import Edge, EdgeType
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            store = GraphStore(root / ".agtoosa" / "graph.db")
            crits = [Node(id=f"criterion:S1:AC-{n}", node_type=NodeType.CRITERION, name=f"AC-{n}", path="docs/specs/s1.md") for n in (1, 2)]
            store.insert_batch([Node(id="story:S1", node_type=NodeType.STORY, name="S1", path="docs/specs/s1.md"),
                                Node(id="file:tests/test_a.py", node_type=NodeType.FILE, name="test_a.py", path="tests/test_a.py"), *crits],
                               [Edge(source_id="story:S1", target_id=c.id, edge_type=EdgeType.DEFINES) for c in crits])
            data = VisualizerEngine(store, workspace_root=root).extract_graph_data()
            self.assertEqual((data["workspaceMetadata"]["criteriaTested"], data["workspaceMetadata"]["criteriaTotal"]), (0, 2))
            store.insert_batch([], [Edge(source_id="file:tests/test_a.py", target_id=crits[0].id, edge_type=EdgeType.VERIFIES)])
            engine = VisualizerEngine(store, workspace_root=root)
            data = engine.extract_graph_data()
            self.assertEqual((data["workspaceMetadata"]["criteriaTested"], data["storyData"][0]["criteria_tested"]), (1, 1))
            html = engine.generate_html()
            for claim in ("100% Verified", "100% Mapped", "AST Verified"):
                self.assertNotIn(claim, html)

    def test_server_agent_enforce_endpoint(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            db_path = root / ".agtoosa" / "graph.db"
            db_path.parent.mkdir(parents=True, exist_ok=True)
            store = GraphStore(db_path)

            server = run_studio_server(store, root, port=0, auto_port=True)
            actual_port = server.server_port
            t = threading.Thread(target=server.serve_forever, daemon=True)
            t.start()

            try:
                url = f"http://127.0.0.1:{actual_port}/api/agent/enforce"
                req = urllib.request.Request(
                    url,
                    data=json.dumps({"with_git_hooks": False}).encode("utf-8"),
                    headers={"Content-Type": "application/json", "X-Agtoosa-Token": server.session_token},
                    method="POST"
                )
                with urllib.request.urlopen(req) as resp:
                    self.assertEqual(resp.status, 200)
                    res_data = json.loads(resp.read().decode("utf-8"))
                    self.assertTrue(res_data["is_enforced"])
                    self.assertIn("AGENTS.md", res_data["installed_files"])

                # Verify files written to disk
                self.assertTrue((root / "AGENTS.md").exists())
                self.assertTrue((root / "CLAUDE.md").exists())
            finally:
                server.shutdown()
                server.server_close()


if __name__ == "__main__":
    unittest.main()
