"""Regressions found by running Agtoosa on a real project with the pre-graph AgToosa layout."""

from pathlib import Path

import pytest

import agtoosa
from agtoosa.cli.main import main
from agtoosa.core.agent_rules import RULES_START_TAG, AgentWorkflowEnforcer
from agtoosa.core.context_selection import select_context
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.core.submodular import SubmodularContextOptimizer
from agtoosa.graph.query import compute_impact
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.review.socratic_audit import SocraticAuditEngine
from agtoosa.workflow import legacy_migrate, next_router, workflow_skills
from agtoosa.workflow.studio_data import StudioData

OLD_PLAN = """# Master-Plan

## Active Cycle

| ID | Title | Type | Estimate | Status | Tasks Done |
|----|-------|------|----------|--------|-----------|
| DEV-005a | Feature: Triage report | Feature | L | 🔧 Awaiting Manual | 16/20 |
| DEV-004 | Feature: Lifecycle | Feature | M | 🏁 Shipped | 9/9 |

## Backlog

| ID | Title | Type | Estimate | Epic | Priority | Clarity | Status |
|----|-------|------|----------|------|----------|---------|--------|
| DEV-005b | Feature: Ledger | Feature | M | DEV-100 | P1 | ready | 🟦 Todo |

## Epics

| ID | Title | Stories | Status |
|----|-------|---------|--------|
| DEV-100 | Epic: Routine | 2 open | 🟨 In Progress |
"""
OLD_RULES = "<!-- AgToosa v0.3.63 START -->\n# Old rules\nUse `/agtoosa-build`.\n<!-- AgToosa END -->\n"


def old_plan(root: Path, text: str = OLD_PLAN) -> None:
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "Master-Plan.md").write_text(text, encoding="utf-8")


def graph_of(root: Path, nodes, edges) -> GraphStore:
    (root / ".agtoosa").mkdir(exist_ok=True)
    store = GraphStore(root / ".agtoosa" / "graph.db")
    store.insert_batch(nodes, edges)
    return store


# -- stories in the old plan layout --------------------------------------------------------------

def test_next_finds_the_active_story_of_an_old_plan(tmp_path):  # DEV-309 AC-1
    old_plan(tmp_path)
    d = next_router.decide(tmp_path)
    assert d.story is not None and d.story.id == "DEV-005a"
    assert "16/20" in d.reason and "Awaiting Manual" in d.reason
    assert "write its spec" not in d.reason


def test_old_plan_rows_keep_their_status_and_leave_epics_out(tmp_path):  # DEV-309 AC-1
    old_plan(tmp_path)
    stories = next_router.load_stories(tmp_path)
    assert set(stories) == {"DEV-005a", "DEV-004", "DEV-005b"}
    assert [s.id for s in next_router.backlog(stories)] == ["DEV-005a", "DEV-005b"]


def test_nested_test_links_to_existing_spec_by_portable_id(tmp_path):
    # DEV-351 AC-1
    from agtoosa.parser import ParserEngine

    root = tmp_path / "existing workspace"
    spec = root / "docs/specs/spec-DEV-901-demo.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("# DEV-901: Demo\n\n> **Status:** Build-ready\n\n## Acceptance Criteria\n\n"
                    "- **AC-1**: works\n\n## Tasks\n\n- [ ] **Task 1.1**: Update `src/pkg/demo.py`\n",
                    encoding="utf-8")
    code = root / "src/pkg/demo.py"
    code.parent.mkdir(parents=True)
    code.write_text("def demo(): return 1\n", encoding="utf-8")
    test = root / "tests/demo cases/test_demo.py"
    test.parent.mkdir(parents=True)
    test.write_text("from src.pkg.demo import demo\n\ndef test_demo():\n    # DEV-901 AC-1\n    assert demo() == 1\n",
                    encoding="utf-8")
    store = GraphStore(root / ".agtoosa/graph.db")
    ParserEngine().index_workspace(root, store)
    links = {(e["source_id"], e["edge_type"], e["target_id"]) for e in store.get_all_edges()
             if e["provenance"] == "spec-link"}
    assert ("file:src/pkg/demo.py", "implements", "story:DEV-901") in links
    assert ("file:tests/demo cases/test_demo.py", "verifies", "criterion:DEV-901:AC-1") in links


def test_a_written_spec_wins_over_the_old_plan_row(tmp_path):  # DEV-309 AC-1
    old_plan(tmp_path, OLD_PLAN.replace("DEV-005a", "DEV-007"))
    (tmp_path / "docs" / "specs").mkdir()
    (tmp_path / "docs" / "specs" / "spec-DEV-007-new.md").write_text(
        "# DEV-007: New title\n\n> **Status:** Planned\n\n## Acceptance Criteria\n- **AC-1**: x\n\n"
        "## Tasks\n- [ ] **Task 1.1**: step\n", encoding="utf-8")
    story = next_router.load_stories(tmp_path)["DEV-007"]
    assert story.has_spec and story.title == "New title"


def test_an_old_plan_with_broken_rows_does_not_fail(tmp_path):  # DEV-309 AC-1
    old_plan(tmp_path, "## Active Cycle\n\n| ID | Title | Status |\n|---|---|---|\n| DEV-1 |\n| | | |\n| note |\n")
    assert next_router.decide(tmp_path).phase


@pytest.mark.parametrize("status", ["🏁 Shipped", "✅ Done", "**Completed**", "Shipped"])
def test_a_finished_status_is_read_with_any_leading_mark(status):  # DEV-309 AC-1
    assert next_router.Story(id="DEV-1", title="x", status=status).is_done


@pytest.mark.parametrize("status", ["🔧 Awaiting Manual", "🟨 In Progress", "⬜ Not done yet", ""])
def test_an_open_status_is_not_read_as_finished(status):  # DEV-309 AC-1
    assert not next_router.Story(id="DEV-1", title="x", status=status).is_done


def test_next_and_onboarding_name_the_migration(tmp_path, capsys):  # DEV-309 AC-1
    old_plan(tmp_path)
    (tmp_path / "docs" / "AgToosa_Agent.md").write_text("old\n", encoding="utf-8")
    assert "agtoosa migrate legacy" in next_router.decide(tmp_path).reason
    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph"]) == 0
    assert "agtoosa migrate legacy" in capsys.readouterr().out


def test_studio_lists_old_plan_stories(tmp_path):  # DEV-309 AC-1
    old_plan(tmp_path)
    data = StudioData(tmp_path)
    assert "DEV-005a" in data.specs()["empty"]
    assert "DEV-005a" in data.plan()["empty"]


# -- blast radius for a name shared by several symbols --------------------------------------------

@pytest.fixture
def twin_store(tmp_path):
    nodes = [Node(id=f"class:{p}:Box", name="Box", node_type=NodeType.CLASS, path=p) for p in ("a_old.py", "z_main.py")]
    nodes += [Node(id=f"func:use.py:u{i}", name=f"u{i}", node_type=NodeType.FUNCTION, path="use.py") for i in range(3)]
    edges = [Edge(source_id=f"func:use.py:u{i}", target_id="class:z_main.py:Box", edge_type=EdgeType.CALLS) for i in range(3)]
    return graph_of(tmp_path, nodes, edges)


def test_impact_picks_the_symbol_that_is_used_and_says_it_was_a_choice(twin_store):  # DEV-309 AC-2
    res = compute_impact(twin_store, "Box")
    assert res["target"]["path"] == "z_main.py" and res["impacted_count"] == 3
    assert "class:a_old.py:Box" in res["ambiguity"] and "class:z_main.py:Box" in res["ambiguity"]


def test_impact_by_exact_id_has_no_warning(twin_store):  # DEV-309 AC-2
    res = compute_impact(twin_store, "class:a_old.py:Box")
    assert res["target"]["path"] == "a_old.py" and "ambiguity" not in res


def test_impact_command_prints_the_other_matches(twin_store, tmp_path, capsys):  # DEV-309 AC-2
    assert main(["-C", str(tmp_path), "graph", "impact", "Box", "--no-refresh"]) == 0
    assert "class:a_old.py:Box" in capsys.readouterr().out


# -- query keeps the best match ------------------------------------------------------------------

def test_query_keeps_the_best_match_when_many_cheap_ones_compete():  # DEV-309 AC-3
    main_fn = {"id": "main", "name": "evaluate", "node_type": "function", "path": "pkg/triage.py",
               "docstring": "Turn triage facts into ranked findings. " * 6}
    helpers = [{"id": f"h{i}", "name": f"_h{i}", "node_type": "function", "path": "pkg/triage.py", "docstring": ""}
               for i in range(200)]
    report = select_context("how does triage work", [main_fn, *helpers], [], {}, 400,
                            lambda n: f"def {n['name']}: {n['docstring']}")
    assert "main" in {n["id"] for n in report["selected"]}
    assert report["tokens_used"] <= 400


def test_pinned_items_stay_within_budget_and_the_ratio_stays_a_ratio():  # DEV-309 AC-3
    cands = [{"id": f"c{i}", "name": f"c{i}"} for i in range(6)]
    opt = SubmodularContextOptimizer([{"id": "s"}], cands, {("s", c["id"]): 0 for c in cands}, lambda s, c: 0.5)
    report = opt.optimize(10, [8, 8, 2, 2, 2, 2], pinned=[0, 1])
    ids = [c["id"] for c in report["selected"]]
    assert ids[0] == "c0" and "c1" not in ids and report["tokens_used"] <= 10
    assert 0 < report["certified_ratio"] <= 1


# -- audit noise ---------------------------------------------------------------------------------

def test_audit_ignores_docs_tests_and_ordinary_functions(tmp_path):  # DEV-309 AC-4
    fn = lambda i, path="pkg/m.py": Node(id=f"func:{path}:{i}", name=i, node_type=NodeType.FUNCTION, path=path)
    nodes = [fn("hub")] + [fn(f"f{i}") for i in range(40)] + [fn(f"t{i}", "tests/test_m.py") for i in range(30)]
    nodes += [fn("helper", "tests/test_m.py"), Node(id="doc:README.md", name="README.md", node_type=NodeType.DOC, path="README.md")]
    call = lambda a, b: Edge(source_id=a, target_id=b, edge_type=EdgeType.CALLS)
    edges = [call(f"func:pkg/m.py:f{i}", "func:pkg/m.py:hub") for i in range(40)]
    edges += [call(f"func:pkg/m.py:f{i}", f"func:pkg/m.py:f{(i + k) % 40}") for i in range(40) for k in (1, 2)]
    edges += [call(f"func:tests/test_m.py:t{i}", "func:tests/test_m.py:helper") for i in range(30)]
    edges += [Edge(source_id="doc:README.md", target_id=f"func:pkg/m.py:f{i}", edge_type=EdgeType.REFERENCES) for i in range(40)]
    gods = SocraticAuditEngine(graph_of(tmp_path, nodes, edges), tmp_path).detect_god_nodes(product_code_only=True)
    assert [g.name for g in gods] == ["hub"]


# -- onboarding ----------------------------------------------------------------------------------

def test_old_managed_rules_are_replaced_and_user_text_is_kept(tmp_path):  # DEV-309 AC-5
    (tmp_path / "CLAUDE.md").write_text("# Mine\n\n" + OLD_RULES + "\nKeep this line.\n", encoding="utf-8")
    result = AgentWorkflowEnforcer(tmp_path).install_all()
    text = (tmp_path / "CLAUDE.md").read_text(encoding="utf-8")
    assert "Old rules" not in text and "AgToosa v0.3.63" not in text
    assert "# Mine" in text and "Keep this line." in text and text.count(RULES_START_TAG) == 1
    assert result["retired_rules"] == ["CLAUDE.md"]


def test_an_unclosed_old_block_is_left_alone(tmp_path):  # DEV-309 AC-5
    body = "<!-- AgToosa v0.3.63 START -->\n# Old rules\nmy notes\n"
    (tmp_path / "AGENTS.md").write_text(body, encoding="utf-8")
    assert AgentWorkflowEnforcer(tmp_path).install_all()["retired_rules"] == []
    assert "my notes" in (tmp_path / "AGENTS.md").read_text(encoding="utf-8")


def test_internal_skills_are_installed_only_in_the_agtoosa_repo(tmp_path):  # DEV-309 AC-6
    workflow_skills.install_workflows(tmp_path)
    assert not list(tmp_path.rglob("agi*"))
    assert (tmp_path / ".claude/skills/ag/SKILL.md").exists()


def test_reinstall_removes_managed_internal_skills_but_keeps_user_ones(tmp_path):  # DEV-309 AC-6
    managed = tmp_path / ".claude/skills/agi-plan/SKILL.md"
    mine = tmp_path / ".claude/skills/agi-build/SKILL.md"
    for path, text in ((managed, workflow_skills.MANAGED_MARKER), (mine, "my own skill")):
        path.parent.mkdir(parents=True)
        path.write_text(text, encoding="utf-8")
    workflow_skills.install_workflows(tmp_path)
    assert not managed.exists() and mine.read_text(encoding="utf-8") == "my own skill"


# -- Studio badge --------------------------------------------------------------------------------

def test_studio_shows_the_real_version_and_no_fixed_readiness_claim(tmp_path):  # DEV-309 AC-8
    store = graph_of(tmp_path, [Node(id="func:a.py:f", name="f", node_type=NodeType.FUNCTION, path="a.py")], [])
    store.set_metadata("last_review_verdict", "BLOCKED")
    page = VisualizerEngine(store).generate_html()
    assert "Production Ready" not in page and "v1.0.0" not in page
    assert f"v{agtoosa.__version__}" in page and '"lastReviewVerdict": "BLOCKED"' in page


# -- migrating after onboarding ------------------------------------------------------------------

@pytest.mark.parametrize("ending", [b"\n", b"\r\n"], ids=["lf", "crlf"])
def test_legacy_revert_restores_moved_and_modified_bytes(tmp_path, ending):
    # DEV-351 AC-2
    command = tmp_path / ".claude/commands/agtoosa-build.md"
    command.parent.mkdir(parents=True)
    rules = tmp_path / "AGENTS.md"
    original = {
        command: ending.join([b"# Build", "Café".encode("utf-8"), b""]),
        rules: ending.join([b"# Rules", "東京".encode("utf-8"), b""]),
    }
    for path, data in original.items():
        path.write_bytes(data)
    result = legacy_migrate.apply(tmp_path)
    assert not result["data_lost"] and not command.exists()
    assert rules.read_bytes() != original[rules]
    backup = tmp_path / result["backup"]
    for path, data in original.items():
        assert (backup / path.relative_to(tmp_path)).read_bytes() == data
    legacy_migrate.revert(tmp_path, result["id"])
    assert {path: path.read_bytes() for path in original} == original


def test_migration_leaves_the_current_skills_in_place(tmp_path):  # DEV-309 AC-7
    old_plan(tmp_path)
    old = tmp_path / ".claude" / "commands" / "agtoosa-build.md"
    old.parent.mkdir(parents=True)
    old.write_text("old command\n", encoding="utf-8")
    workflow_skills.install_workflows(tmp_path)
    moved = {o["src"] for o in legacy_migrate.plan(tmp_path) if o["op"] == "move"}
    assert ".claude/commands/agtoosa-build.md" in moved
    assert not [m for m in moved if "/skills/" in m]


def test_onboarding_a_current_project_does_not_suggest_the_migration(tmp_path, capsys):  # DEV-309 AC-1
    for _ in range(2):
        assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph"]) == 0
    assert "migrate legacy" not in capsys.readouterr().out


def test_a_migrated_project_is_not_told_to_migrate_again(tmp_path):  # DEV-309 AC-1
    old_plan(tmp_path)
    assert "migrate legacy" not in next_router.decide(tmp_path).reason
    assert "migrate legacy" not in StudioData(tmp_path).specs()["empty"]


def test_onboarding_names_an_undo_command_that_finds_the_rules_change(tmp_path, capsys):  # DEV-309 AC-5
    (tmp_path / "CLAUDE.md").write_text(OLD_RULES + "\nmine\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph"]) == 0
    assert "agtoosa undo list" in capsys.readouterr().out
