"""Tests for AST parsers."""

import sys
import tempfile
import unittest
from pathlib import Path

# Ensure repository root is on sys.path if run directly as a script
repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import NodeType, EdgeType
from agtoosa.parser.python_parser import PythonASTParser
from agtoosa.parser.shell_parser import ShellScriptParser
from agtoosa.parser.doc_parser import MarkdownDocParser


class TestParsers(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_scanned_python_paths_match_graph_ids(self):
        # DEV-351 AC-1
        from agtoosa.parser.scanner import scan_workspace_report

        rel = "service layer/src/main.py"
        source = self.root / rel
        source.parent.mkdir(parents=True)
        source.write_text("def greet(): return 'hello'\n", encoding="utf-8")
        report = scan_workspace_report(self.root)
        self.assertIn(source, report.files)
        nodes, _ = PythonASTParser().parse(source, self.root)
        self.assertEqual({node.path for node in nodes}, {rel})
        self.assertIn("file:" + rel, {node.id for node in nodes})
        self.assertIn("func:" + rel + ":greet", {node.id for node in nodes})

    def test_python_parser(self):
        py_file = self.root / "sample.py"
        py_file.write_text(
            '''"""Sample module."""
import os
from math import sqrt

class Calculator:
    """A math calculator."""
    def add(self, a, b):
        return a + b

def run():
    calc = Calculator()
    return calc.add(1, 2)
''',
            encoding="utf-8"
        )

        parser = PythonASTParser()
        self.assertTrue(parser.can_parse(py_file))

        nodes, edges = parser.parse(py_file, self.root)

        # Check nodes
        node_types = [n.node_type for n in nodes]
        self.assertIn(NodeType.FILE, node_types)
        self.assertIn(NodeType.IMPORT, node_types)
        self.assertIn(NodeType.CLASS, node_types)
        self.assertIn(NodeType.FUNCTION, node_types)

        calc_node = next(n for n in nodes if n.name == "Calculator")
        self.assertEqual(calc_node.docstring, "A math calculator.")

        add_node = next(n for n in nodes if n.name == "add")
        self.assertIn("self", add_node.metadata["args"])

        # Check edges
        edge_types = [e.edge_type for e in edges]
        self.assertIn(EdgeType.IMPORTS, edge_types)
        self.assertIn(EdgeType.CONTAINS, edge_types)

    def test_shell_parser(self):
        sh_file = self.root / "deploy.sh"
        sh_file.write_text(
            '''#!/usr/bin/env bash
source config.env

setup_env() {
    echo "setting up"
}

function deploy() {
    setup_env
}
''',
            encoding="utf-8"
        )

        parser = ShellScriptParser()
        self.assertTrue(parser.can_parse(sh_file))

        nodes, edges = parser.parse(sh_file, self.root)

        func_names = [n.name for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertIn("setup_env", func_names)
        self.assertIn("deploy", func_names)

        import_names = [n.name for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertIn("config.env", import_names)

    def test_js_ts_parser(self):
        from agtoosa.parser.js_ts_parser import JavaScriptTypeScriptParser

        ts_file = self.root / "component.ts"
        ts_file.write_text(
            '''import { useState, useEffect } from "react";
import axios from "axios";

export class DataService extends BaseService {
    fetchData() {}
}

export const useData = () => {
    return true;
};

function helper() {
    return 42;
}
''',
            encoding="utf-8"
        )

        parser = JavaScriptTypeScriptParser()
        self.assertTrue(parser.can_parse(ts_file))

        nodes, edges = parser.parse(ts_file, self.root)

        import_names = [n.name for n in nodes if n.node_type == NodeType.IMPORT]
        self.assertIn("react", import_names)
        self.assertIn("axios", import_names)

        class_names = [n.name for n in nodes if n.node_type == NodeType.CLASS]
        self.assertIn("DataService", class_names)

        func_names = [n.name for n in nodes if n.node_type == NodeType.FUNCTION]
        self.assertIn("useData", func_names)
        self.assertIn("helper", func_names)

        edge_types = [e.edge_type for e in edges]
        self.assertIn(EdgeType.IMPORTS, edge_types)
        self.assertIn(EdgeType.CONTAINS, edge_types)
        self.assertIn(EdgeType.INHERITS, edge_types)

    def test_markdown_doc_references_existing_workspace_files(self):
        (self.root / "install.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        (self.root / "scripts").mkdir()
        (self.root / "scripts" / "check.py").write_text("print('ok')\n", encoding="utf-8")
        (self.root / "docs").mkdir()
        runbook = self.root / "docs" / "runbook.md"
        runbook.write_text("# Runbook\n", encoding="utf-8")
        readme = self.root / "README.md"
        readme.write_text(
            "# Install\n"
            "Plain mention: install.sh\n"
            "Backticked mention: `scripts/check.py`\n"
            "Relative link: [runbook](docs/runbook.md)\n"
            "Remote layout link: [install](https://raw.githubusercontent.com/org/repo/main/install.sh)\n"
            "Missing path: `missing/not-there.sh`\n",
            encoding="utf-8",
        )

        parser = MarkdownDocParser()
        self.assertTrue(parser.can_parse(readme))
        _nodes, edges = parser.parse(readme, self.root)

        refs = {
            (edge.target_id, edge.provenance)
            for edge in edges
            if edge.edge_type == EdgeType.REFERENCES
        }
        targets = {target_id for target_id, _provenance in refs}
        self.assertIn("file:install.sh", targets)
        self.assertIn("file:scripts/check.py", targets)
        self.assertIn("file:docs/runbook.md", targets)
        self.assertNotIn("file:README.md", targets)
        self.assertFalse(any("not-there.sh" in target_id for target_id in targets))
        self.assertTrue(any(target_id == "file:install.sh" and provenance == "doc_markdown_link"
                            for target_id, provenance in refs))


if __name__ == "__main__":
    unittest.main()
