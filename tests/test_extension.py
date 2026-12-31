"""Automated test suite for VS Code & Cursor Extension (DEV-013)."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from agtoosa import __version__
from agtoosa.cli.main import main
from agtoosa.graph.store import GraphStore
from agtoosa.core.model import Node, Edge, NodeType, EdgeType

REPO_ROOT = Path(__file__).resolve().parent.parent


class TestExtensionManifest(unittest.TestCase):
    """Verify VS Code / Cursor extension manifest validity and configuration."""

    def setUp(self):
        self.pkg_path = REPO_ROOT / "extension" / "package.json"
        self.assertTrue(self.pkg_path.exists())
        with open(self.pkg_path, "r", encoding="utf-8") as f:
            self.pkg = json.load(f)

    def test_extension_version_alignment(self):
        pkg_version = self.pkg.get("version")
        clean_version = __version__.split("-")[0]
        self.assertTrue(
            pkg_version.startswith(clean_pkg_version := clean_version),
            f"Extension package.json version ({pkg_version}) does not match clean package version ({clean_version})"
        )

    def test_extension_contributed_views(self):
        views = self.pkg.get("contributes", {}).get("views", {}).get("agtoosa-sidebar", [])
        view_ids = [v["id"] for v in views]
        self.assertIn("agtoosa.architectureView", view_ids)
        self.assertIn("agtoosa.blastRadiusView", view_ids)
        self.assertIn("agtoosa.driftFindingsView", view_ids)

    def test_extension_contributed_commands(self):
        commands = self.pkg.get("contributes", {}).get("commands", [])
        cmd_ids = [c["command"] for c in commands]
        self.assertIn("agtoosa.rebuildGraph", cmd_ids)
        self.assertIn("agtoosa.openVisualizer", cmd_ids)
        self.assertIn("agtoosa.runReview", cmd_ids)
        self.assertIn("agtoosa.inspectBlastRadius", cmd_ids)
        self.assertIn("agtoosa.rememberRule", cmd_ids)
        self.assertIn("agtoosa.pruneDeadSymbol", cmd_ids)
        self.assertIn("agtoosa.decoupleCycle", cmd_ids)
        self.assertIn("agtoosa.toggleHotspots", cmd_ids)

    def test_extension_configuration(self):
        props = self.pkg.get("contributes", {}).get("configuration", {}).get("properties", {})
        self.assertIn("agtoosa.enableCodeLens", props)
        self.assertIn("agtoosa.enableDiagnostics", props)
        self.assertIn("agtoosa.enableGutterHotspots", props)
        self.assertIn("agtoosa.enableQuickFixRefactoring", props)

    def test_extension_script_syntax(self):
        ext_js = REPO_ROOT / "extension" / "extension.js"
        self.assertTrue(ext_js.exists())
        content = ext_js.read_text(encoding="utf-8")

        self.assertIn("function activate(", content)
        self.assertIn("function deactivate(", content)
        self.assertIn("class AgtoosaCodeLensProvider", content)
        self.assertIn("class AgtoosaArchitectureTreeProvider", content)
        self.assertIn("class AgtoosaBlastRadiusProvider", content)
        self.assertIn("class AgtoosaGutterDecorator", content)
        self.assertIn("class AgtoosaCodeActionProvider", content)

        # If node executable is available, verify syntax
        node_bin = shutil.which("node")
        if node_bin:
            res = subprocess.run([node_bin, "-c", str(ext_js)], capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, f"extension.js syntax error: {res.stderr}")

    def test_vsix_packaging_script(self):
        """Verify build_vsix generates a valid OPC/VSIX archive with manifests."""
        import zipfile
        from scripts.build_extension import build_vsix

        with tempfile.TemporaryDirectory() as tmp_dir:
            out_dir = Path(tmp_dir)
            vsix_file = build_vsix(REPO_ROOT, output_dir=out_dir)
            self.assertTrue(vsix_file.exists())
            self.assertTrue(vsix_file.name.startswith(f"agtoosa-vscode-{__version__}.vsix"))

            with zipfile.ZipFile(vsix_file, "r") as z:
                names = z.namelist()
                self.assertIn("extension.vsixmanifest", names)
                self.assertIn("[Content_Types].xml", names)
                self.assertIn("extension/package.json", names)
                self.assertIn("extension/extension.js", names)
                self.assertIn("extension/resources/hot.svg", names)
                self.assertIn("extension/resources/error.svg", names)
                self.assertIn("extension/resources/cold.svg", names)

                manifest_xml = z.read("extension.vsixmanifest").decode("utf-8")
                self.assertIn(f'Version="{__version__}"', manifest_xml)
                self.assertIn('Id="agtoosa-vscode"', manifest_xml)


ZOMBIE = {"name": "_old", "path": "src/shop.py", "start_line": 3, "safe_to_delete": True}
PRUNE = "agtoosa.pruneDeadSymbol"


@unittest.skipIf(shutil.which("node") is None, "needs node")
class TestExtensionRefactorActions(unittest.TestCase):
    """The extension's own code, run in node with a stand-in editor and command line."""

    def run_extension(self, replies=(), zombies=(ZOMBIE,), **given):
        report = {"match": "dead-code --min-confidence", "stdout": json.dumps({"zombies": list(zombies)})}
        case = {"file": "src/shop.py", "line": 2, "lineText": "def _old():", "replies": [*replies, report], **given}
        res = subprocess.run([shutil.which("node"), str(REPO_ROOT / "tests" / "extension_stub.js"), json.dumps(case)],
                             capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_heatmap_gutter(self):
        # DEV-373 AC-1
        symbols = [{"id": key, "name": key, "start_line": n}
                   for n, key in enumerate(("busy", "failed", "idle", "missing"), 1)]
        heat = [{"node_id": "busy", "call_count": 100, "error_rate": 0},
                {"node_id": "failed", "call_count": 101, "error_rate": 0.05},
                {"node_id": "idle", "call_count": 0, "error_rate": 0},
                {"node_id": "other", "name": "missing", "call_count": 300, "error_rate": 0}]
        graph = {"match": "graph symbols", "stdout": json.dumps(symbols)}
        out = self.run_extension([graph, {"match": "telemetry heatmap", "stdout": json.dumps(heat)}], gutter=True)
        self.assertEqual(out["calls"][1]["args"][2:], ["telemetry", "heatmap", "--top", "10000", "--json"])
        self.assertEqual(out["decorations"], {"hot": [0], "error": [1], "cold": [2]})
        for reply in ({"code": 2}, {"stdout": "bad json"}, {"stdout": "[]"}):
            out = self.run_extension([graph, {"match": "telemetry", **reply}], gutter=True)
            self.assertEqual(out["decorations"], {"hot": [], "error": [], "cold": []})
            self.assertEqual(out["shown"], [])

    def test_gutter_arguments_parse_in_cli(self):
        # DEV-373 AC-3
        import io
        from contextlib import redirect_stdout
        graph = {"match": "graph symbols", "stdout": json.dumps([{"id": "shop", "start_line": 3}])}
        out = self.run_extension([graph], gutter=True)
        with tempfile.TemporaryDirectory() as workspace, redirect_stdout(io.StringIO()) as stdout:
            state = Path(workspace) / ".agtoosa"
            state.mkdir()
            store = GraphStore(state / "graph.db")
            # Put the active symbol below the CLI's default top twenty.
            store.save_telemetry_batch([{"node_id": str(i), "call_count": 200} for i in range(20)]
                                       + [{"node_id": "shop", "call_count": 100}])
            self.assertEqual(main(["-C", workspace, *out["calls"][1]["args"][2:]]), 0)
            self.assertEqual(json.loads(stdout.getvalue())[20]["node_id"], "shop")
        heat = {"match": "telemetry", "stdout": stdout.getvalue()}
        for mode, delayed, expected in (("disable", heat, []), ("refresh", {"code": 1}, [2])):
            first = {"match": "telemetry", "defer": True, **delayed}
            out = self.run_extension([graph, first, heat], gutter=True, overlap=mode)
            self.assertEqual(out["decorations"], {"hot": expected, "error": [], "cold": []})

    def test_prune_is_offered_only_where_the_report_says_it_is_safe(self):
        # DEV-364 AC-3
        self.assertIn(PRUNE, self.run_extension()["actions"])
        self.assertNotIn(PRUNE, self.run_extension(line=8)["actions"])
        self.assertNotIn(PRUNE, self.run_extension(file="src/other.py")["actions"])
        self.assertNotIn(PRUNE, self.run_extension(zombies=[{**ZOMBIE, "safe_to_delete": False}])["actions"])

    def test_prune_removes_the_one_symbol_and_shows_how_to_undo_it(self):
        # DEV-364 AC-3: from the quick fix and from the command palette
        done = {"match": "--apply", "stdout": json.dumps({"status": "applied", "tests": "passed", "backup_id": "prune_1"})}
        for passed in (True, False):
            out = self.run_extension([done], command=PRUNE, confirm=True, **{"pass": passed})
            changes = [c for c in out["calls"] if "--apply" in c["args"]]
            self.assertEqual(len(changes), 1)
            self.assertEqual(changes[0]["args"][2:], ["refactor", "dead-code", "--apply", "--json", "--only", "src/shop.py:_old:3"])
            self.assertIn("agtoosa refactor rollback prune_1", out["shown"][-1]["text"])

    def test_a_refused_prune_says_why_and_is_not_run_again(self):
        # DEV-364 AC-3
        refused = {"match": "--apply", "code": 1, "stdout": json.dumps({"status": "noop", "error": "your tests need it"})}
        broken = {"match": "--apply", "code": 2, "stderr": "unrecognized arguments"}
        for reply, reason in ((refused, "your tests need it"), (broken, "unrecognized arguments")):
            out = self.run_extension([reply], command=PRUNE, confirm=True)
            self.assertEqual(len([c for c in out["calls"] if "--apply" in c["args"]]), 1)
            self.assertEqual(out["shown"][-1]["kind"], "error")
            self.assertIn(reason, out["shown"][-1]["text"])

    def test_nothing_runs_without_a_yes_a_safe_symbol_or_a_saved_file(self):
        # DEV-364 AC-3
        for case in ({"confirm": False}, {"confirm": True, "line": 8}, {"confirm": True, "dirty": True}):
            out = self.run_extension(command=PRUNE, **case)
            self.assertEqual([c for c in out["calls"] if "--apply" in c["args"]], [])

    def test_uv_is_used_without_a_shell_only_when_the_command_is_missing(self):
        # DEV-364 AC-3
        replies = [{"command": "agtoosa", "match": "", "code": "ENOENT"},
                   {"command": "uv", "match": "--apply", "stdout": json.dumps({"status": "applied", "backup_id": "b"})}]
        odd = {**ZOMBIE, "path": "src/$(x) y.py"}
        out = self.run_extension(replies, zombies=[odd], file="src/$(x) y.py", command=PRUNE, confirm=True)
        change = [c for c in out["calls"] if c["command"] == "uv" and "--apply" in c["args"]]
        self.assertEqual(change[0]["args"][:2] + change[0]["args"][-1:], ["run", "agtoosa", "src/$(x) y.py:_old:3"])
        self.assertFalse(change[0]["shell"])

    def test_a_blocked_review_shows_its_findings_and_the_cycle_action(self):
        # DEV-364 AC-3
        for named in ("_old", "src/shop.py"):
            finding = {"severity": "ERROR", "category": "CYCLE", "symbol_or_path": named, "message": "loop"}
            out = self.run_extension([{"match": "review --json", "code": 1, "stdout": json.dumps({"findings": [finding]})}])
            self.assertEqual(out["tree"], [f"🚫 [CYCLE] in {named}"])
            self.assertIn("agtoosa.decoupleCycle", out["actions"])

    def test_a_review_that_cannot_run_is_not_an_all_clear(self):
        # DEV-364 AC-3
        out = self.run_extension([{"match": "review --json", "code": 3, "stderr": "no graph"}])
        self.assertEqual(out["tree"], ["⚠️ The review could not run"])
        clean = self.run_extension([{"match": "review --json", "stdout": json.dumps({"findings": []})}])
        self.assertIn("Zero architectural drift", clean["tree"][0])


class TestCLISymbolsAndJSONAPI(unittest.TestCase):
    """Test CLI commands consumed by the IDE extension (symbols, explain, impact)."""

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name)
        self.agtoosa_dir = self.workspace / ".agtoosa"
        self.agtoosa_dir.mkdir()
        self.db_path = self.agtoosa_dir / "graph.db"
        self.store = GraphStore(self.db_path)

        # Insert dummy nodes and edges
        f1 = Node(id="file:src/service.py", name="service.py", node_type=NodeType.FILE, path="src/service.py")
        c1 = Node(id="class:src/service.py:DataService", name="DataService", node_type=NodeType.CLASS, path="src/service.py", start_line=10, end_line=50, docstring="Core data handling service.")
        m1 = Node(id="func:src/service.py:fetch_records", name="fetch_records", node_type=NodeType.FUNCTION, path="src/service.py", start_line=20, end_line=35, docstring="Retrieve records.")
        caller1 = Node(id="func:src/api.py:get_data", name="get_data", node_type=NodeType.FUNCTION, path="src/api.py", start_line=5, end_line=15)

        e1 = Edge(source_id=f1.id, target_id=c1.id, edge_type=EdgeType.CONTAINS, provenance="test")
        e2 = Edge(source_id=c1.id, target_id=m1.id, edge_type=EdgeType.CONTAINS, provenance="test")
        e3 = Edge(source_id=caller1.id, target_id=m1.id, edge_type=EdgeType.CALLS, provenance="test")

        self.store.insert_batch([f1, c1, m1, caller1], [e1, e2, e3])

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_cli_graph_symbols_json(self):
        import io
        from contextlib import redirect_stdout

        f = io.StringIO()
        with redirect_stdout(f):
            ret = main(["-C", str(self.workspace), "graph", "symbols", "src/service.py", "--json"])

        self.assertEqual(ret, 0)
        output = f.getvalue()
        symbols = json.loads(output)

        self.assertEqual(len(symbols), 2)
        names = [s["name"] for s in symbols]
        self.assertIn("DataService", names)
        self.assertIn("fetch_records", names)

        fetch_sym = next(s for s in symbols if s["name"] == "fetch_records")
        self.assertEqual(fetch_sym["start_line"], 20)
        self.assertEqual(fetch_sym["end_line"], 35)
        self.assertEqual(fetch_sym["caller_count"], 1)  # DataService contains the method but does not call it.
        self.assertEqual(fetch_sym["top_callers"], ["get_data"])

    def test_cli_graph_explain_json(self):
        import io
        from contextlib import redirect_stdout

        f = io.StringIO()
        with redirect_stdout(f):
            ret = main(["-C", str(self.workspace), "graph", "explain", "fetch_records", "--json"])

        self.assertEqual(ret, 0)
        output = f.getvalue()
        res = json.loads(output)

        self.assertEqual(res["node"]["name"], "fetch_records")
        self.assertTrue(len(res["incoming"]) > 0)

    def test_cli_graph_impact_json(self):
        import io
        from contextlib import redirect_stdout

        f = io.StringIO()
        with redirect_stdout(f):
            ret = main(["-C", str(self.workspace), "graph", "impact", "fetch_records", "--json"])

        self.assertEqual(ret, 0)
        output = f.getvalue()
        res = json.loads(output)

        self.assertEqual(res["target"]["name"], "fetch_records")
        self.assertTrue(res["impacted_count"] > 0)


if __name__ == "__main__":
    unittest.main()
