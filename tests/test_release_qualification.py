"""Offline qualification: only the provider and operator evidence are simulated."""

import contextlib
import io
import json
import sys
import tomllib
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

from agtoosa import __version__
from agtoosa.cli.main import main
from agtoosa.mcp.server import MCPServer
from agtoosa.security import approvals
from agtoosa.workflow import autonomy, dispatch, hybrid_agents
from tests.test_orchestration import DispatchCase, SPEC, TEST_COMMAND, git


class ReleaseQualification(DispatchCase):
    body = (
        "## 3. Tasks\n\n- [ ] **Task 1.1**: create one.txt (AC-1)\n\n"
        "## 5. Evidence\n\nNone yet.\n\n## Work packages\n\n"
        "- **WP-1**: one | files: one.txt | tasks: 1.1 | role: docs\n"
    )

    def cli(self, *args, expected=0):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = main(["-C", str(self.root), *args, "--json"])
        self.assertEqual(code, expected, output.getvalue())
        return json.loads(output.getvalue())

    def test_stale_ci_blocks_then_same_candidate_integrates(self):
        # DEV-390 AC-1
        home = str(self.root.parent)
        with patch.dict("os.environ", {"HOME": home, "USERPROFILE": home}):
            self.exercise_delivery()

    def exercise_delivery(self):
        from agtoosa.workflow import verified_loop

        root = self.root
        (root / "docs/Master-Plan.md").write_text("# Master-Plan\n", encoding="utf-8")
        (root / "check.py").write_text(
            "from pathlib import Path\nassert Path('one.txt').read_text().strip() == 'one'\n",
            encoding="utf-8",
        )
        git(root, "add", "-A")
        git(root, "commit", "-qm", "test: require the requested output")
        base = git(root, "rev-parse", "HEAD").strip()
        self.assertTrue(approvals.spec_signature(root, "DEV-900", root / SPEC).check.valid)
        (root / dispatch.CONFIG).write_text(json.dumps({
            "test_command": TEST_COMMAND,
            "providers": {"writer": {"kind": "local", "model": "fixture", "profile": {"roles": ["docs"]}}},
            "routing": {"attempt_tokens": 2000, "attempt_seconds": 30},
        }), encoding="utf-8")
        autonomy.set_policy(root, "full-auto", scope="run", run="qualification", permissions=["integrate"])
        args = ("next", "auto", "--until", "backlog-empty", "--run", "qualification",
                "--delivery-driver", sys.executable)
        revisions = []

        def evidence(driver, action, tree, state):
            self.assertEqual(action, "verify")
            revision = git(tree, "rev-parse", "HEAD").strip()
            self.assertEqual(revision, state["revision"])
            self.assertIn("writer", state["builders"])
            revisions.append(revision)
            passed = {"revision": revision, "passed": True}
            return {
                "tests": [dict(passed, story="DEV-900", criterion="AC-1", test="check.py")],
                "review": dict(passed, reviewer="independent"),
                "architecture": passed,
                "ci": dict(passed, revision=base if len(revisions) == 1 else revision),
            }

        diff = "--- /dev/null\n+++ b/one.txt\n@@ -0,0 +1 @@\n+one\n"
        with patch.object(verified_loop.release_plan, "PLAN", PureWindowsPath("docs/Master-Plan.md")), \
                patch.object(hybrid_agents, "_native", return_value=(diff, 80)) as transport, \
                patch.object(verified_loop.Driver, "__call__", evidence):
            failure = self.cli(*args, expected=1)
            self.assertIn("ci: stale", failure["error"])
            self.assertEqual(git(root, "rev-parse", "HEAD").strip(), base)
            self.assertFalse((root / "one.txt").exists())
            pending = autonomy.load_checkpoint(root, run="qualification")
            self.assertEqual(pending["stage"], "candidate")
            self.assertNotEqual(pending["revision"], base)
            result = self.cli(*args)
            self.assertEqual(result["status"], "backlog-empty")
            self.assertEqual(result["integrated"], 1)
            transport.assert_called_once()
        self.assertEqual(revisions, [pending["revision"]] * 2)
        self.assertEqual(git(root, "rev-parse", "main").strip(), pending["revision"])
        self.assertEqual(autonomy.load_checkpoint(root, run="qualification")["stage"], "integrated")
        self.assertEqual((root / "one.txt").read_text().strip(), "one")
        self.assertTrue((root / "docs/archive/specs" / SPEC.name).is_file())
        self.assertIn("DEV-900", (root / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertEqual(git(root, "status", "--porcelain"), "")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["-C", str(root), "graph", "build"]), 0)
        report = self.cli("graph", "trust")
        reply = MCPServer(root).handle_message({
            "jsonrpc": "2.0", "id": 1, "method": "resources/read",
            "params": {"uri": "agtoosa://graph/trust"},
        })
        self.assertEqual(json.loads(reply["result"]["contents"][0]["text"]), report)
        self.assertEqual(report["freshness"]["status"], "current")

    def test_distribution_contract(self):
        # DEV-390 AC-2
        project = Path(__file__).resolve().parents[1]
        metadata = tomllib.loads((project / "pyproject.toml").read_text(encoding="utf-8"))["project"]
        extension = json.loads((project / "extension/package.json").read_text(encoding="utf-8"))
        reply = MCPServer(self.root).handle_message({"id": 1, "method": "initialize", "params": {}})
        self.assertEqual(metadata["dependencies"], [])
        self.assertEqual(metadata["version"], __version__)
        self.assertEqual(extension["version"], __version__)
        self.assertEqual(self.cli("version")["version"], __version__)
        self.assertEqual(reply["result"]["serverInfo"]["version"].split("-")[0], __version__.split("-")[0])
