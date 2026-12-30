"""Cited context packets (DEV-255)."""

import json

import pytest

from agtoosa.cli.main import main
from agtoosa.core import citations as cit
from agtoosa.core.context_compiler import ContextCompiler
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import context_evidence as ce

SPEC = """# DEV-900: Export widgets

> **Status:** Planned

## 2. Acceptance Criteria

- **AC-1**: widgets export through export_widgets

## 3. Tasks

- [ ] **Task 1.1**: write export_widgets
"""


@pytest.fixture
def ws(tmp_path):
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/spec-DEV-900-export.md").write_text(SPEC, encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/exporter.py").write_text('import missing_lib\n\n\ndef export_widgets(items):\n    """Export widgets to CSV."""\n    return items\n', encoding="utf-8")
    (tmp_path / "data.xyz").write_text("unsupported language file\n", encoding="utf-8")
    (tmp_path / "big.txt").write_bytes(b"x" * (2 * 1024 * 1024 + 10))
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    return tmp_path


def compile_pack(ws):
    store = GraphStore(ws / ".agtoosa/graph.db")
    comp = ContextCompiler(store, ws)
    return store, comp, comp.compile_context("DEV-900")


def test_every_item_has_a_citation_that_resolves(ws):
    store, comp, pack = compile_pack(ws)
    assert "[src:" in pack and comp.last_items
    for item in comp.last_items:
        c = item["citation"]
        assert c["revision"] and c["reason"]
        assert cit.resolves(ws, cit.Citation(c["path"], c["start_line"], c["end_line"], c["revision"], c["reason"], c["freshness"]))
    assert any(i["citation"]["path"] == "pkg/exporter.py" for i in comp.last_items)


def test_edit_without_rebuild_is_flagged_stale(ws):
    (ws / "pkg/exporter.py").write_text("# edited\n" + (ws / "pkg/exporter.py").read_text(encoding="utf-8"), encoding="utf-8")
    store, comp, pack = compile_pack(ws)
    assert "stale" in pack
    report = ce.explain(store, ws, "DEV-900")
    assert any(i["citation"]["path"] == "pkg/exporter.py" for i in report["stale"])


def test_deleted_file_is_flagged_missing(ws):
    (ws / "pkg/exporter.py").unlink()
    store, comp, _ = compile_pack(ws)
    assert any(i["citation"]["freshness"] == cit.MISSING for i in comp.last_items)


def test_coverage_reports_unresolved_unsupported_and_oversized(ws):
    cov = ce.coverage(GraphStore(ws / ".agtoosa/graph.db"), ws)
    assert cov["unresolved_imports"]["count"] >= 1
    assert cov["unsupported_files"]["by_extension"].get(".xyz") == 1
    assert cov["files_over_limit"]["count"] == 1 and cov["files_over_limit"]["sample"] == ["big.txt"]


def test_explain_cli_and_rubric_report(ws, capsys):
    assert main(["-C", str(ws), "context", "explain", "DEV-900", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["included"] and "coverage" in data and "excluded" in data
    rubric = ws / "rubric.json"
    rubric.write_text(json.dumps({"tasks": [{"target": "DEV-900", "query": "export widgets", "expect": ["pkg/exporter.py"]}]}), encoding="utf-8")
    assert main(["-C", str(ws), "context", "eval", "--rubric", str(rubric), "--json"]) == 0
    row = json.loads(capsys.readouterr().out)["tasks"][0]
    assert row["pack_tokens"] > 0 and row["baseline_tokens"] > 0 and row["pack_recall"] == 1.0


def test_missing_target_is_an_error(ws):
    assert main(["-C", str(ws), "context", "explain", "DEV-404"]) == 1
