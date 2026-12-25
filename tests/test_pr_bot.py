"""Automated test suite for DEV-029: PR Blast Radius & Breaking Schema Review Bot."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock
import io

from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.graph.store import GraphStore
from agtoosa.review.pr_bot import (
    PRReviewEngine,
    PRBotCommentFormatter,
    post_or_update_pr_comment,
    STICKY_PR_BOT_MARKER
)
from agtoosa.cli.main import main

from test_change_base import branched, commit, write


class TestPRReviewBot(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name)
        self.db_path = self.workspace / ".agtoosa" / "graph.db"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.store = GraphStore(self.db_path)

        # 1. Setup sample graph:
        # File nodes
        f1 = Node(id="file:app/api.py", name="api.py", node_type=NodeType.FILE, path="app/api.py")
        f2 = Node(id="file:app/service.py", name="service.py", node_type=NodeType.FILE, path="app/service.py")

        # Function nodes
        fn_checkout = Node(
            id="func:app/api.py:checkout",
            name="checkout",
            node_type=NodeType.FUNCTION,
            path="app/api.py",
            start_line=10,
            end_line=25
        )
        fn_process_payment = Node(
            id="func:app/service.py:process_payment",
            name="process_payment",
            node_type=NodeType.FUNCTION,
            path="app/service.py",
            start_line=15,
            end_line=30
        )
        fn_caller = Node(
            id="func:app/client.py:run_job",
            name="run_job",
            node_type=NodeType.FUNCTION,
            path="app/client.py",
            start_line=5,
            end_line=12
        )

        # Endpoint node (FastAPI /checkout route)
        ep = Node(
            id="endpoint:POST:/checkout",
            name="POST /checkout",
            node_type=NodeType.ENDPOINT,
            path="app/api.py",
            start_line=10,
            metadata={"http_method": "POST", "path": "/checkout", "framework": "fastapi"}
        )

        # Topic node (Kafka orders topic)
        top = Node(
            id="topic:orders.v1",
            name="orders.v1",
            node_type=NodeType.TOPIC,
            path="app/service.py",
            start_line=20,
            metadata={"topic": "orders.v1", "broker": "kafka"}
        )

        # Edges
        e_route = Edge(source_id=ep.id, target_id=fn_checkout.id, edge_type=EdgeType.ROUTES_TO)
        e_call = Edge(source_id=fn_checkout.id, target_id=fn_process_payment.id, edge_type=EdgeType.CALLS)
        e_pub = Edge(source_id=fn_process_payment.id, target_id=top.id, edge_type=EdgeType.PUBLISHES)
        e_sub = Edge(source_id=fn_caller.id, target_id=top.id, edge_type=EdgeType.SUBSCRIBES)

        self.store.insert_batch(
            [f1, f2, fn_checkout, fn_process_payment, fn_caller, ep, top],
            [e_route, e_call, e_pub, e_sub]
        )

        # Ingest sample telemetry
        self.store.save_telemetry_batch([
            {
                "node_id": fn_process_payment.id,
                "call_count": 15000,
                "total_duration_ms": 637500.0,
                "error_count": 300
            }
        ])

        self.engine = PRReviewEngine(self.store, self.workspace)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_pr_analysis_with_routes_and_events(self):
        """Verify PRReviewEngine detects modified symbols, impacted routes, and impacted topics."""
        # Simulate git diff modifying lines 18-22 of app/service.py (touches process_payment)
        diff_ranges = {
            "app/service.py": [(18, 22)]
        }

        analysis = self.engine.analyze(diff_ranges=diff_ranges)

        # Check modified symbols
        self.assertEqual(len(analysis["modified_symbols"]), 1)
        sym = analysis["modified_symbols"][0]
        self.assertEqual(sym["name"], "process_payment")
        self.assertEqual(sym["caller_count"], 1)

        # Check production risk tier (15,000 calls -> P0_CRITICAL)
        self.assertEqual(analysis["production_risk_tier"], "P0_CRITICAL")
        self.assertEqual(analysis["total_traffic_at_risk"], 15000)

        # Check impacted topics (process_payment publishes to orders.v1)
        self.assertEqual(len(analysis["impacted_topics"]), 1)
        top = analysis["impacted_topics"][0]
        self.assertEqual(top["name"], "orders.v1")
        self.assertEqual(top["broker"], "kafka")
        self.assertIn(sym["id"], top["touched_publishers"])

    def test_markdown_comment_formatting(self):
        """Verify PRBotCommentFormatter produces clean GitHub Markdown with marker and tables."""
        diff_ranges = {
            "app/api.py": [(12, 14)]
        }
        analysis = self.engine.analyze(diff_ranges=diff_ranges)
        formatter = PRBotCommentFormatter(analysis)
        md = formatter.format_markdown(pr_number=42)

        self.assertIn(STICKY_PR_BOT_MARKER, md)
        self.assertIn("## 🏛️ Agtoosa Architecture & Blast Radius Bot", md)
        self.assertIn("Overall Gate Verdict", md)
        self.assertIn("Production Traffic Risk", md)
        self.assertIn("Impacted HTTP API Routes", md)
        self.assertIn("/checkout", md)

    @patch("urllib.request.urlopen")
    def test_github_pr_comment_posting(self, mock_urlopen):
        """Verify post_or_update_pr_comment correctly calls GitHub API."""
        # 1. Simulate empty existing comments (POST new comment)
        mock_resp_list = MagicMock()
        mock_resp_list.read.return_value = b"[]"
        mock_resp_list.__enter__.return_value = mock_resp_list

        mock_resp_post = MagicMock()
        mock_resp_post.read.return_value = json.dumps({"id": 101, "body": "test"}).encode("utf-8")
        mock_resp_post.__enter__.return_value = mock_resp_post

        mock_urlopen.side_effect = [mock_resp_list, mock_resp_post]

        res = post_or_update_pr_comment(
            repo="owner/repo",
            pr_number=123,
            comment_body=f"{STICKY_PR_BOT_MARKER}\nHello",
            token="ghp_fake_token"
        )
        self.assertEqual(res["id"], 101)

    def test_cli_ci_pr_bot_json(self):
        """Verify 'agtoosa ci pr-bot --json' executes cleanly."""
        out_f = self.workspace / "comment.md"
        with patch.object(PRReviewEngine, "get_git_diff_ranges", return_value={"app/api.py": [(12, 15)]}):
            code = main([
                "-C", str(self.workspace),
                "ci", "pr-bot",
                "-o", str(out_f),
                "--json"
            ])
            self.assertEqual(code, 0)
            self.assertTrue(out_f.exists())
            comment_text = out_f.read_text(encoding="utf-8")
            self.assertIn(STICKY_PR_BOT_MARKER, comment_text)


def bot_repo(tmp_path: Path) -> Path:
    repo = tmp_path / "up"
    branched(repo)
    write(repo, "lib.py", "def shared():\n    return 1\n")
    for i in range(20):
        write(repo, f"use{i}.py", f"from lib import shared\n\n\ndef call_{i}():\n    return shared()\n")
    commit(repo, "wide")
    (repo / ".git" / "info" / "exclude").write_text(".agtoosa/\n", encoding="utf-8")
    assert main(["-C", str(repo), "graph", "build"]) == 0
    return repo


def test_the_bot_lists_widely_used_code_and_agrees_with_the_gate(tmp_path):
    # DEV-317 AC-7 AC-9
    from agtoosa.review.ci import run_ci_gate
    repo = bot_repo(tmp_path)
    store = GraphStore(repo / ".agtoosa" / "graph.db")
    analysis = PRReviewEngine(store, repo).analyze(base_ref="main")
    _, gate, _ = run_ci_gate(store, repo, base_ref="main")
    assert analysis["verdict"] == gate.verdict == "APPROVED"
    assert analysis["modified_files"] == gate.modified_files and "theirs.py" not in gate.modified_files
    assert {s["name"] for s in analysis["modified_symbols"]} >= {"shared", "call_0"}
    comment = PRBotCommentFormatter(analysis).format_markdown()
    assert "Widely used code you changed" in comment and "20 direct callers" in comment
    assert "Drift Alarms" not in comment


def test_the_bot_shows_a_committed_file_that_is_missing_from_the_graph(tmp_path):
    # DEV-317 AC-9
    repo = bot_repo(tmp_path)
    write(repo, "late.py")
    commit(repo, "late")
    analysis = PRReviewEngine(GraphStore(repo / ".agtoosa" / "graph.db"), repo).analyze(base_ref="main")
    assert any(f["category"] == "UNLINKED_CODE" and f["symbol_or_path"] == "late.py" for f in analysis["findings"])


def test_the_bot_never_approves_a_base_it_cannot_read(tmp_path, capsys):
    # DEV-317 AC-6
    repo = bot_repo(tmp_path)
    capsys.readouterr()
    assert main(["-C", str(repo), "ci", "pr-bot", "--base", "nope"]) == 0
    out = capsys.readouterr().out
    assert "Not checked" in out and "Architecture_Gate-WARNING" in out and "APPROVED" not in out


def test_measured_traffic_still_warns(tmp_path):
    # DEV-317 AC-7
    repo = bot_repo(tmp_path)
    store = GraphStore(repo / ".agtoosa" / "graph.db")
    shared = next(n["id"] for n in store.get_all_nodes() if n["name"] == "shared" and n["node_type"] == "function")
    with patch.object(store, "get_all_telemetry", return_value={shared: {"call_count": 5000, "error_rate": 0.0}}):
        analysis = PRReviewEngine(store, repo).analyze(base_ref="main")
    assert (analysis["production_risk_tier"], analysis["verdict"]) == ("P1_HIGH", "WARNING")



if __name__ == "__main__":
    unittest.main()
