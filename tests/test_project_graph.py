"""Unified project knowledge graph: new node and edge kinds, cited answers, freshness, survival (DEV-278)."""

import json
import re
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph import project_graph
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.mcp.server import MCPServer
from agtoosa.parser import ParserEngine

SPEC = """# DEV-900: Calc totals

> **Status:** In Progress

## 2. Acceptance Criteria

- **AC-1**: Totals add integers.

## 3. Tasks

- [ ] **Task 1.1**: Write total().
"""
ADR = "# ADR-900: Use integer sums\n\n**Status**: Accepted\n\nWe sum integers in `calc.py` for DEV-900.\n"
PLAN = """### Wave 9 - test wave

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|
| 1 | DEV-900 | Calc totals | - | [spec](specs/spec-DEV-900-calc.md) |
"""
PRS = '{"number": 7, "title": "Add totals", "state": "merged", "stories": ["DEV-900"], "files": ["calc.py"]}\n'
RUNS = '{"id": "r1", "agent": "builder", "status": "passed", "stories": ["DEV-900"], "files": ["calc.py"], "tests": ["tests/test_calc.py"]}\n'


def _build(root: Path) -> GraphStore:
    (root / "docs" / "specs").mkdir(parents=True)
    (root / "docs" / "adr").mkdir()
    (root / "tests").mkdir()
    (root / ".agtoosa").mkdir()
    (root / "calc.py").write_text("def total(a, b):\n    return a + b\n", encoding="utf-8")
    (root / "tests" / "test_calc.py").write_text("from calc import total\n\n\ndef test_total():\n    assert total(1, 2) == 3\n", encoding="utf-8")
    (root / "docs" / "specs" / "spec-DEV-900-calc.md").write_text(SPEC, encoding="utf-8")
    (root / "docs" / "adr" / "ADR-900-sums.md").write_text(ADR, encoding="utf-8")
    (root / "docs" / "Master-Plan.md").write_text(PLAN, encoding="utf-8")
    (root / ".agtoosa" / "prs.jsonl").write_text(PRS, encoding="utf-8")
    (root / ".agtoosa" / "runs.jsonl").write_text(RUNS, encoding="utf-8")
    store = GraphStore(root / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(root, store)
    # Manual links a person records: code implements the story, a test verifies the criterion, evidence backs it.
    store.insert_batch(
        [Node(id="evidence:E900", name="E900 test run", node_type=NodeType.EVIDENCE, path="tests/test_calc.py")],
        [Edge("file:calc.py", "story:DEV-900", EdgeType.IMPLEMENTS, "manual"),
         Edge("file:tests/test_calc.py", "criterion:DEV-900:AC-1", EdgeType.VERIFIES, "manual"),
         Edge("criterion:DEV-900:AC-1", "evidence:E900", EdgeType.EVIDENCED_BY, "manual")])
    project_graph.ingest_project_records(root, store)
    return store


@pytest.fixture
def ws(tmp_path):
    return tmp_path, _build(tmp_path)


CANONICAL = [
    ("Which code, tests and decisions support DEV-900?", ["calc.py", "ADR-900"]),
    ("What decisions affect calc.py?", ["ADR-900"]),
    ("Which pull requests touched DEV-900?", ["PR #7"]),
    ("What evidence proves DEV-900?", ["E900"]),
    ("Which agent runs worked on DEV-900?", ["Run r1"]),
]


@pytest.mark.parametrize("question,expected", CANONICAL)
def test_canonical_questions_are_answered_with_citations(ws, question, expected):
    root, store = ws
    result = project_graph.ask_project(store, root, question)
    text = "\n".join(result["answer"])
    for needle in expected:
        assert needle in text
    cited = {c["n"] for c in result["citations"]}
    assert cited
    for line in result["answer"]:
        marks = re.findall(r"\[(\d+)\]", line)
        assert marks, f"uncited claim: {line}"
        assert {int(m) for m in marks} <= cited
    assert all(c["freshness"] in ("current", "stale", "unknown") for c in result["citations"])


def test_new_node_and_edge_kinds_link_to_code_specs_and_tests(ws):
    _, store = ws
    kinds = {n["node_type"] for n in store.get_all_nodes()}
    assert {"decision", "plan_item", "agent_run", "pr", "evidence"} <= kinds
    edges = {(e["source_id"], e["target_id"], e["edge_type"]) for e in store.get_all_edges()}
    assert ("decision:ADR-900", "file:calc.py", "decides") in edges
    assert ("decision:ADR-900", "story:DEV-900", "decides") in edges
    assert ("plan_item:DEV-900", "story:DEV-900", "plans") in edges
    assert ("agent_run:r1", "file:tests/test_calc.py", "ran") in edges
    assert ("pr:7", "story:DEV-900", "reviews") in edges
    assert ("evidence:E900", "criterion:DEV-900:AC-1", "proves") in edges


def test_fresh_index_reads_current_and_edits_make_citations_stale(ws):
    root, store = ws
    before = project_graph.ask_project(store, root, "Which code supports DEV-900?")
    assert before["freshness"]["stale"] == 0 and before["freshness"]["current"] > 0
    (root / "calc.py").write_text("def total(a, b):\n    return a + b + 0\n", encoding="utf-8")
    after = project_graph.ask_project(store, root, "Which code supports DEV-900?")
    by_id = {c["id"]: c["freshness"] for c in after["citations"]}
    assert by_id["file:calc.py"] == "stale"
    only_stale = project_graph.ask_project(store, root, "What changed since the index for DEV-900?")
    assert only_stale["citations"] and all(c["freshness"] == "stale" for c in only_stale["citations"])


def test_deleted_source_is_stale_and_unindexed_graph_is_unknown(ws, tmp_path_factory):
    root, store = ws
    (root / "calc.py").unlink()
    got = project_graph.ask_project(store, root, "Which code supports DEV-900?")
    assert {c["id"]: c["freshness"] for c in got["citations"]}["file:calc.py"] == "stale"

    empty_root = tmp_path_factory.mktemp("nostate")
    cold = GraphStore(empty_root / "g.db")
    cold.insert_batch([Node(id="story:DEV-1", name="DEV-1: x", node_type=NodeType.STORY, path="s.md")], [])
    res = project_graph.ask_project(cold, empty_root, "DEV-1")
    assert res["indexed"] is False
    assert res["citations"][0]["freshness"] == "unknown"


def test_no_match_returns_no_claims(ws):
    root, store = ws
    res = project_graph.ask_project(store, root, "zzzqqq nothing")
    assert res["citations"] == []
    assert res["answer"] == ["No project records match this question."]
    assert project_graph.ask_project(store, root, "")["citations"] == []


def test_records_survive_clean_rebuild_and_deleted_sources(ws):
    root, store = ws
    ParserEngine().index_workspace(root, store, clean=True)
    assert store.get_node("pr:7") and store.get_node("decision:ADR-900") and store.get_node("evidence:E900")
    assert any(e["edge_type"] == "proves" for e in store.get_all_edges())
    (root / ".agtoosa" / "prs.jsonl").unlink()
    ParserEngine().index_workspace(root, store)
    assert store.get_node("pr:7") is not None
    statuses = {s["path"]: s["status"] for s in store.get_project_sources()}
    assert statuses[".agtoosa/prs.jsonl"] == "missing"
    stale = project_graph.ask_project(store, root, "Which pull requests touched DEV-900?")
    assert {c["id"]: c["freshness"] for c in stale["citations"]}["pr:7"] == "stale"


def test_failed_extraction_keeps_previous_records(ws):
    root, store = ws
    (root / ".agtoosa" / "runs.jsonl").write_text('{"id": "r2"\nnot json\n', encoding="utf-8")
    report = project_graph.ingest_project_records(root, store)
    assert any("runs.jsonl" in f for f in report["failures"])
    assert store.get_node("agent_run:r1") is not None
    assert store.get_node("agent_run:r2") is None
    res = project_graph.ask_project(store, root, "Which agent runs worked on DEV-900?")
    assert res["ingest_failures"] and "Run r1" in "\n".join(res["answer"])
    (root / ".agtoosa" / "runs.jsonl").write_text('{"agent": "no id"}\n', encoding="utf-8")
    assert project_graph.ingest_project_records(root, store)["failures"]
    assert store.get_node("agent_run:r1") is not None


def test_missing_sources_are_not_an_error(tmp_path):
    (tmp_path / "a.py").write_text("def f():\n    pass\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store)
    assert project_graph.ingest_project_records(tmp_path, store) == {
        "records": 0, "edges": 0, "sources": 0, "failures": []}


def test_changed_source_replaces_its_records(ws):
    root, store = ws
    (root / ".agtoosa" / "prs.jsonl").write_text(PRS.replace('"number": 7', '"number": 8'), encoding="utf-8")
    project_graph.ingest_project_records(root, store)
    assert store.get_node("pr:8") and store.get_node("pr:7") is None


def test_schema_migration_upgrades_version_one_database(tmp_path):
    db = tmp_path / "g.db"
    store = GraphStore(db)
    store.set_metadata("schema_version", "1")
    with store._get_connection() as conn:
        conn.execute("DROP TABLE project_sources;")
    upgraded = GraphStore(db)
    assert upgraded.get_metadata("schema_version") == str(GraphStore.SCHEMA_VERSION) == "3"
    assert upgraded.get_project_sources() == []


def test_cli_query_project_prints_cited_answer_and_json(ws, capsys):
    root, _ = ws
    assert main(["-C", str(root), "query", "project", "Which pull requests touched DEV-900?"]) == 0
    out = capsys.readouterr().out
    assert "PR #7" in out and "Citations:" in out and "Freshness:" in out
    assert main(["-C", str(root), "query", "project", "What evidence proves DEV-900?", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["citations"] and data["freshness"]["current"] >= 1


def test_cli_plain_query_still_runs_budgeted_query(ws, capsys):
    root, _ = ws
    assert main(["-C", str(root), "query", "total"]) == 0
    assert "Token-Budgeted Topology Context" in capsys.readouterr().out


def test_cli_query_project_without_graph_fails_cleanly(tmp_path, capsys):
    assert main(["-C", str(tmp_path), "query", "project", "anything"]) == 1


def test_mcp_ask_project_tool(ws):
    root, _ = ws
    server = MCPServer(root)
    tools = [t["name"] for t in server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]]
    assert "agtoosa_ask_project" in tools
    resp = server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {
        "name": "agtoosa_ask_project", "arguments": {"question": "Which pull requests touched DEV-900?"}}})
    data = json.loads(resp["result"]["content"][0]["text"])
    assert any(c["id"] == "pr:7" for c in data["citations"])


def test_studio_bundles_project_lens_with_story_chain(ws):
    root, store = ws
    html = VisualizerEngine(store, workspace_root=root).generate_html()
    assert 'id="project-lens-select"' in html
    assert "ProjectLensEngine" in html
    assert '"projectChains":' in html and "DEV-900" in html
