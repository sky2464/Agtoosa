"""Slash commands name steps that exist, and use the plan and the graph (DEV-310)."""

import argparse
import json
import re
import shlex

import pytest

from agtoosa.cli.main import main
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph import project_graph
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.review.intelligence import ReviewIntelligenceEngine
from agtoosa.review.socratic_audit import SocraticAuditEngine
from agtoosa.workflow import next_router, plan_health, plan_overview, plan_sync, planning
from agtoosa.workflow import workflow_skills as ws

ALL = ws.WORKFLOWS + ws.OPTIONAL_WORKFLOWS
SAMPLE = {"<DEV-id>": "DEV-001", "DEV-n=<number>": "DEV-1=2", "<n>": "1", "<name>": "demo", "<scan id>": "scan1", "SCAN-n": "SCAN-001",
          "DEV-n": "DEV-001"}


class Accepted(Exception):
    """The real parser took the command; nothing was run."""


def named_commands():
    for skill in ALL:
        for text in re.findall(r"`(agtoosa [^`]+)`", skill.body):
            for raw, value in SAMPLE.items():
                text = text.replace(raw, value)
            if text == "agtoosa query":  # named in the list of six commands, without its question
                text += " x"
            yield pytest.param(skill.name, re.sub(r"<[^>]+>", "x", text), id=f"{skill.name}: {text}")


@pytest.mark.parametrize("skill,command", list(named_commands()))
def test_every_named_command_is_accepted(skill, command, monkeypatch, tmp_path):
    # DEV-310 AC-7
    real = argparse.ArgumentParser.parse_args

    def parse_only(self, args=None, namespace=None):
        raise Accepted(real(self, args, namespace))

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", parse_only)
    words = shlex.split(command)[1:]
    if words[:2] == ["refactor", "rollback"]:
        # DEV-313 AC-6: the emergency rollback path answers before argparse, even with -C.
        assert main(["-C", str(tmp_path)] + words) == 1
        return
    with pytest.raises(Accepted):
        main(["-C", str(tmp_path)] + words)


@pytest.mark.parametrize("skill", ALL, ids=lambda s: s.name)
def test_frontmatter_is_quoted_so_a_colon_stays_valid_yaml(skill):
    # DEV-310 AC-7
    line = skill.render().splitlines()[2]
    assert json.loads(line.removeprefix("description: ")) == skill.description


def test_each_ag_command_uses_the_graph_and_build_reviews_before_it_commits():
    # DEV-310 AC-8
    bodies = {w.name: w.body for w in ws.WORKFLOWS}
    uses = {"ag-status": "linked code and tests", "ag-next": "project graph links", "ag-plan": "agtoosa graph impact",
            "ag-build": "agtoosa graph impact", "ag-ship": "linked code, tests", "ag-handoff": "from the graph"}
    for name, text in uses.items():
        assert text in bodies[name], name
    assert bodies["ag-build"].index("agtoosa review --strict") < bodies["ag-build"].index("--done --test")


# ---- a small project ----------------------------------------------------------------------------

def spec(root, sid, status="Build-ready", tasks="- [ ] **Task 1.1**: Add totals in `shop.py` (AC-1)", deps="None recorded.", where="docs/specs"):
    path = root / where / f"spec-{sid}-x.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {sid}: Story {sid}\n\n> **Status:** {status}\n\n## Acceptance Criteria\n\n- **AC-1**: one\n- **AC-2**: two\n\n"
                    f"## Tasks\n\n{tasks}\n\n## Dependencies\n\n- {deps}\n", encoding="utf-8")
    return path


def plan(root, rows, heading="Wave 1 — first", body=""):
    (root / "docs").mkdir(exist_ok=True)
    table = "".join(f"| {i} | {sid} | Story {sid} | — | [spec](specs/spec-{sid}-x.md) |\n" for i, sid in enumerate(rows, 1))
    (root / "docs/Master-Plan.md").write_text(f"# Plan\n\n## Next Development Queue\n\n### {heading}\n\n{body}\n\n"
                                              f"| # | Story | Title | Issue | Spec |\n|---|---|---|---|---|\n{table}\n", encoding="utf-8")


@pytest.fixture
def shop(tmp_path):
    spec(tmp_path, "DEV-001")
    plan(tmp_path, ["DEV-001"])
    (tmp_path / "shop.py").write_text("def total(items):\n    return sum(items)\n", encoding="utf-8")
    (tmp_path / "till.py").write_text("from shop import total\n\n\ndef pay(items):\n    return total(items)\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_shop.py").write_text("from shop import total\n\n\ndef test_total():\n    # DEV-001 AC-1\n    assert total([1]) == 1\n", encoding="utf-8")
    return tmp_path


def index(root):
    store = GraphStore(root / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(root, store)
    return store


def links_of(store):
    return {(e["source_id"], e["edge_type"], e["target_id"]) for e in store.get_all_edges() if e["provenance"] == "spec-link"}


def test_build_links_stories_to_code_and_criteria_to_tests(shop):
    # DEV-310 AC-1
    store = index(shop)
    assert links_of(store) == {("file:shop.py", "implements", "story:DEV-001"),
                               ("file:tests/test_shop.py", "verifies", "criterion:DEV-001:AC-1")}
    answer = " ".join(project_graph.ask_project(store, shop, "which code and tests support DEV-001?")["answer"])
    assert "shop.py" in answer and "test_shop.py" in answer


def test_links_follow_the_spec_and_skip_files_that_do_not_exist(shop):
    # DEV-310 AC-1
    index(shop)
    spec(shop, "DEV-001", tasks="- [ ] **Task 1.1**: Change `till.py` and `gone.py`")
    assert ("file:till.py", "implements", "story:DEV-001") in links_of(index(shop))
    assert not any("shop.py" in s and k == "implements" or "gone" in s for s, k, _ in links_of(index(shop)))


def test_spec_links_never_own_code_for_the_drift_gate(shop):
    # DEV-310 AC-1
    store = index(shop)
    review = ReviewIntelligenceEngine(store, shop)
    assert review._spec_links() == {}
    store.insert_batch([], [Edge("file:till.py", "story:DEV-001", EdgeType.IMPLEMENTS, "manual")])
    assert review._spec_links() == {"DEV-001": {"till.py"}}


def test_status_plan_opens_with_the_plan_and_linked_code(shop, capsys):
    # DEV-310 AC-2
    index(shop)
    assert main(["-C", str(shop), "status", "plan"]) == 0
    out = capsys.readouterr().out
    assert out.index("| Wave 1 — first | 1 open: DEV-001 |") < out.index("DEV-001 Story DEV-001: not started, 0/1 tasks") < out.index("Plan health:")
    assert "Code: shop.py (called from 1 other file(s))" in out and "Tests: tests/test_shop.py" in out and "No test cites: AC-2" in out
    assert main(["-C", str(shop), "status", "plan", "--json"]) == 0
    story = json.loads(capsys.readouterr().out)["overview"]["open"][0]
    assert story["graph"] == {"code": ["shop.py"], "tests": ["tests/test_shop.py"], "callers": 1, "unproven": ["AC-2"]}


def test_status_plan_without_a_graph_or_a_plan(shop, tmp_path_factory, capsys):
    # DEV-310 AC-2
    assert main(["-C", str(shop), "status", "plan"]) == 0
    out = capsys.readouterr().out
    assert "1 open: DEV-001" in out and "Run `agtoosa graph build`" in out
    empty = tmp_path_factory.mktemp("empty")
    assert main(["-C", str(empty), "status", "plan"]) == 0
    assert "No docs/Master-Plan.md yet" in capsys.readouterr().out


def test_epics_with_open_boxes_are_part_of_the_plan(shop):
    # DEV-310 AC-2
    (shop / "docs/specs/epic-001-a.md").write_text("# Epic EPIC-001: Big\n\n- [x] one\n- [ ] two\n", encoding="utf-8")
    (shop / "docs/specs/epic-002-b.md").write_text("# Epic EPIC-002: Finished\n\n- [x] one\n", encoding="utf-8")
    parts = plan_overview.overview(shop)["parts"]
    assert [p["part"] for p in parts] == ["Wave 1 — first", "EPIC-001 — Big"] and parts[1]["state"] == "1 of 2 boxes open"


def factor(root, name):
    return next(f for f in plan_health.health(root)["factors"] if f["name"] == name)


def test_health_reports_headings_left_at_planned(tmp_path):
    # DEV-310 AC-3
    spec(tmp_path, "DEV-001", status="✅ Shipped", tasks="- [x] **Task 1.1**: x")
    plan(tmp_path, [], heading="Wave 1 — first (planned 2026-01-01)", body="Order: DEV-001.")
    found = factor(tmp_path, "headings match the work")
    assert found["value"] == 0 and "Wave 1" in found["items"][0]["item"]
    plan(tmp_path, [], heading="Wave 1 — first (delivered 2026-01-02)", body="Order: DEV-001.")
    assert factor(tmp_path, "headings match the work")["value"] == 1
    spec(tmp_path, "DEV-002")
    plan(tmp_path, [], heading="Wave 1 — first (planned 2026-01-01)", body="Order: DEV-001, DEV-002.")
    assert factor(tmp_path, "headings match the work")["value"] == 1


def test_health_reports_a_loop_between_open_stories(tmp_path):
    # DEV-310 AC-3 AC-5
    spec(tmp_path, "DEV-001", deps="DEV-002.")
    spec(tmp_path, "DEV-002", deps="DEV-001.")
    plan(tmp_path, ["DEV-001", "DEV-002"])
    plan_sync.sync(tmp_path)
    loops = factor(tmp_path, "dependencies have no loops")
    assert loops["value"] == 0 and "DEV-001 -> DEV-002 -> DEV-001" in loops["items"][0]["item"]


def test_next_names_a_finished_story_still_in_the_queue(tmp_path):
    # DEV-310 AC-4
    for sid in ("DEV-001", "DEV-002"):
        spec(tmp_path, sid, status="Done", tasks="- [x] **Task 1.1**: x")
    plan(tmp_path, ["DEV-002", "DEV-001"])
    step = next_router.decide(tmp_path).to_dict()
    assert (step["phase"], step["story"], step["skill"]) == ("ship", "DEV-002", "/ag-ship")
    assert step["command"] == ["agtoosa", "ship", "DEV-002", "--readiness"] and "DEV-001" in step["reason"]
    spec(tmp_path, "DEV-003")
    assert next_router.decide(tmp_path).story.id == "DEV-003"  # open work still comes first


def test_next_sends_an_unapproved_spec_to_the_person(shop):
    # DEV-310 AC-4
    assert next_router.decide(shop).to_dict()["skill"] == "/ag-build"
    spec(shop, "DEV-001", status="Planned")
    step = next_router.decide(shop).to_dict()
    assert step["skill"] == "/ag-plan" and "agtoosa spec approve DEV-001" in step["reason"]


def test_next_dry_shows_linked_code_and_suggests_untested_code_when_idle(shop, capsys):
    # DEV-310 AC-4
    index(shop)
    assert main(["-C", str(shop), "next", "dry"]) == 0
    out = capsys.readouterr().out
    assert "Code: shop.py" in out and "Slash command: /ag-build" in out
    spec(shop, "DEV-001", status="Done", tasks="- [x] **Task 1.1**: x")
    plan(shop, [])
    (shop / "tax.py").write_text("def rate():\n    return 1\n", encoding="utf-8")
    for name in ("a", "b"):
        (shop / f"{name}.py").write_text(f"from tax import rate\n\n\ndef use_{name}():\n    return rate()\n", encoding="utf-8")
    index(shop)
    assert main(["-C", str(shop), "next", "dry"]) == 0
    out = capsys.readouterr().out
    assert "rate in tax.py:1, used by 2 files" in out and "total in shop.py" not in out


@pytest.mark.parametrize("text,expected", [
    ("DEV-010; gates all consumers (DEV-011, DEV-012)", ["DEV-010"]),
    ("DEV-010, #71 spec quality gates, #69 constitution.", ["DEV-010"]),
    ("DEV-010, which enables DEV-011.", ["DEV-010"]),
    ("DEV-010. Feeds DEV-011 to DEV-013.", ["DEV-010"]),
    ("Independent of DEV-010 and DEV-011. Feeds DEV-012, which needs data.", []),
    ("DEV-010 not required; DEV-011.", ["DEV-011"]),
    ("DEV-010, DEV-011. Shows DEV-012 runs when present.", ["DEV-010", "DEV-011"]),
    ("Builds on DEV-010 (delivered). Required by DEV-011.", ["DEV-010"]),
    ("EPIC-001 (Foundation Gate Cleared: DEV-010–012)", ["DEV-010", "DEV-011", "DEV-012"]),
])
def test_only_real_dependencies_count(tmp_path, text, expected):
    # DEV-310 AC-5
    assert plan_sync.parse_spec(spec(tmp_path, "DEV-001", deps=text))["depends_on"] == expected


def test_a_loop_among_finished_stories_does_not_stop_planning():
    # DEV-310 AC-5
    data = planning.empty()
    data["stories"] = {"DEV-001": {"status": "done", "depends_on": ["DEV-002"]}, "DEV-002": {"status": "done", "depends_on": ["DEV-001"]},
                       "DEV-003": {"status": "ready", "depends_on": ["DEV-001"]}}
    assert set(planning.order(data)) == {"DEV-001", "DEV-002", "DEV-003"}
    data["stories"]["DEV-001"]["status"] = data["stories"]["DEV-002"]["status"] = "ready"
    with pytest.raises(planning.PlanError, match="dependency cycle"):
        planning.order(data)


@pytest.mark.parametrize("text", ["## Status\n✅ Implemented & Verified\n", "## Status\n- **Status:** ✅ Implemented\n", "> **Status:** Done\n"])
def test_status_under_a_heading_is_read(tmp_path, text):
    # DEV-310 AC-5
    path = tmp_path / "spec-DEV-001-x.md"
    path.write_text(f"# DEV-001: X\n\n{text}", encoding="utf-8")
    assert plan_sync.parse_spec(path)["status"] == "done"


def test_plan_sync_dry_run_writes_nothing(shop, capsys):
    # DEV-310 AC-6
    assert main(["-C", str(shop), "plan", "sync", "--dry-run"]) == 0
    assert "nothing was written" in capsys.readouterr().out and not (shop / "docs/plan/plan.json").exists()


def test_audit_flags_only_the_most_connected_product_code(tmp_path):
    # DEV-310 AC-9
    store = GraphStore(tmp_path / "graph.db")
    files = [Node(f"file:m{i}.py", f"m{i}.py", NodeType.FUNCTION, f"m{i}.py") for i in range(200)]
    tests = [Node(f"file:tests/test_{i}.py", f"test_{i}.py", NodeType.FUNCTION, f"tests/test_{i}.py") for i in range(20)]
    ring = [Edge(f"file:m{i}.py", f"file:m{(i + step) % 200}.py", EdgeType.IMPORTS) for i in range(200) for step in (1, 2, 3)]
    hub = [Edge(f"file:m{i}.py", "file:m0.py", EdgeType.IMPORTS) for i in range(10, 100)]
    busy_test = [Edge("file:tests/test_0.py", f"file:m{i}.py", EdgeType.IMPORTS) for i in range(100, 200)]
    store.insert_batch(files + tests, ring + hub + busy_test)
    engine = SocraticAuditEngine(store, tmp_path)
    assert len(engine.detect_god_nodes()) >= 200
    flagged = [n["path"] for n in engine.run_full_audit()["god_nodes"]]
    assert flagged[0] == "m0.py" and not any(p.startswith("tests/") for p in flagged)
