"""Plan sync from specs and the Master-Plan, preserving person-set values (DEV-288 AC-1)."""

import json
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import plan_sync
from agtoosa.workflow import planning as pl


def write_spec(root: Path, sid: str, title: str, status: str = "Build-ready", deps=(), extra: str = "") -> Path:
    existing = sorted((root / "docs" / "specs").glob(f"spec-{sid}-*.md")) if (root / "docs" / "specs").is_dir() else []
    path = existing[0] if existing else root / "docs" / "specs" / f"spec-{sid}-{title.lower().replace(' ', '-')}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [f"# {sid}: {title}", "", f"> **Status:** {status}", "", "## 2. Acceptance Criteria", "",
             "- **AC-1**: works.", "", "## 3. Tasks", "", "- [ ] **Task 1.1**: step", "", "## 4. Dependencies", ""]
    if deps:
        lines.append("- " + ", ".join(deps) + ".")
    else:
        lines.append("- None.")
    lines.append(extra)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def write_master_plan(root: Path, rows) -> None:
    docs = root / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    lines = ["# Master Plan", "", "## Next Development Queue", "", "### Wave 1 - test", "",
             "| # | Story | Title | Issue | Spec |", "|---|---|---|---|---|"]
    lines += [f"| {n} | {sid} | {title} | — | — |" for n, (sid, title) in enumerate(rows, 1)]
    (docs / "Master-Plan.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def test_sync_creates_plan_from_specs_and_master_plan(tmp_path):
    write_master_plan(tmp_path, [("DEV-001", "Master title one"), ("DEV-002", "Master two"), ("DEV-003", "Tracker only")])
    write_spec(tmp_path, "DEV-001", "Spec title one")
    write_spec(tmp_path, "DEV-002", "Spec two", status="In Progress", deps=("DEV-001",))
    res = plan_sync.sync(tmp_path)
    assert res["created"] and res["written"]
    plan = pl.load(tmp_path)
    assert plan["stories"]["DEV-001"]["title"] == "Spec title one"
    assert plan["stories"]["DEV-001"]["status"] == "ready"
    assert plan["stories"]["DEV-002"]["status"] == "in_progress"
    assert plan["stories"]["DEV-002"]["depends_on"] == ["DEV-001"]
    assert plan["stories"]["DEV-003"]["title"] == "Tracker only"
    assert plan["stories"]["DEV-003"]["status"] == "backlog"
    for field in plan_sync.SYNC_FIELDS:
        assert plan["stories"]["DEV-002"]["origins"][field] == "sync"


def test_sync_updates_changed_docs_but_keeps_person_values(tmp_path):
    write_master_plan(tmp_path, [("DEV-001", "One"), ("DEV-002", "Two")])
    write_spec(tmp_path, "DEV-001", "One", deps=())
    write_spec(tmp_path, "DEV-002", "Two", deps=("DEV-001",))
    plan_sync.sync(tmp_path)
    # A person sets the title and an estimate; sync must not replace either.
    assert main(["-C", str(tmp_path), "plan", "set", "DEV-002", "title=Person title", "estimate=5"]) == 0
    write_spec(tmp_path, "DEV-001", "One updated", status="Done", deps=())
    write_spec(tmp_path, "DEV-002", "Two updated", status="In Progress", deps=("DEV-001",))
    res = plan_sync.sync(tmp_path)
    plan = pl.load(tmp_path)
    two = plan["stories"]["DEV-002"]
    assert two["title"] == "Person title" and two["origins"]["title"] == "person"
    assert two["estimate"] == 5 and two["estimate"] != two.get("origins", {}).get("estimate")
    assert two["status"] == "in_progress" and two["origins"]["status"] == "sync"
    assert plan["stories"]["DEV-001"]["title"] == "One updated"
    assert plan["stories"]["DEV-001"]["status"] == "done"
    assert "DEV-001" in res["changed"] and "DEV-002" in res["changed"]


def test_direct_edit_after_sync_is_detected_as_person_value(tmp_path):
    write_master_plan(tmp_path, [("DEV-001", "One")])
    write_spec(tmp_path, "DEV-001", "One")
    plan_sync.sync(tmp_path)
    plan = pl.load(tmp_path)
    plan["stories"]["DEV-001"]["depends_on"] = ["DEV-900"]
    plan["stories"]["DEV-900"] = {"title": "Person added", "status": "backlog"}
    pl.save(tmp_path, plan)
    write_spec(tmp_path, "DEV-001", "One", deps=())
    plan_sync.sync(tmp_path)
    after = pl.load(tmp_path)
    assert after["stories"]["DEV-001"]["depends_on"] == ["DEV-900"]
    assert after["stories"]["DEV-001"]["origins"]["depends_on"] == "person"


def test_second_sync_with_no_changes_writes_nothing(tmp_path, monkeypatch):
    write_master_plan(tmp_path, [("DEV-001", "One")])
    write_spec(tmp_path, "DEV-001", "One")
    plan_sync.sync(tmp_path)
    plan_file = tmp_path / pl.PLAN
    before = plan_file.read_bytes()
    stat = plan_file.stat()
    called = []
    monkeypatch.setattr(pl, "save", lambda *a, **k: called.append(a))
    res = plan_sync.sync(tmp_path)
    assert res == {**res, "written": False, "changed": []}
    assert called == []
    assert plan_file.read_bytes() == before and plan_file.stat().st_mtime_ns == stat.st_mtime_ns


def test_dependency_ranges_and_delivered_stories_are_parsed(tmp_path):
    write_master_plan(tmp_path, [("DEV-010", "Ten")])
    write_spec(tmp_path, "DEV-010", "Ten", status="Done", deps=("DEV-007–DEV-008",))
    write_spec(tmp_path, "DEV-007", "Seven", status="Done")
    write_spec(tmp_path, "DEV-008", "Eight", status="Done")
    plan_sync.sync(tmp_path)
    plan = pl.load(tmp_path)
    assert plan["stories"]["DEV-010"]["depends_on"] == ["DEV-007", "DEV-008"]
    assert plan["stories"]["DEV-010"]["status"] == "done"


def test_sync_keeps_last_good_file_when_plan_invalid(tmp_path):
    write_master_plan(tmp_path, [("DEV-001", "One")])
    write_spec(tmp_path, "DEV-001", "One")
    path = tmp_path / pl.PLAN
    path.parent.mkdir(parents=True, exist_ok=True)
    bad = '{"version": 1, "stories": {"DEV-001": {"status": "nonsense"}}}'
    path.write_text(bad, encoding="utf-8")
    with pytest.raises(pl.PlanError):
        plan_sync.sync(tmp_path)
    assert path.read_text(encoding="utf-8") == bad


def test_cli_plan_sync_creates_and_reports_json(tmp_path, capsys):
    write_master_plan(tmp_path, [("DEV-001", "One")])
    write_spec(tmp_path, "DEV-001", "One", deps=())
    assert main(["-C", str(tmp_path), "plan", "sync", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["written"] and data["created"] and data["stories"] == 1
    assert (tmp_path / pl.PLAN).is_file()
    assert main(["-C", str(tmp_path), "plan", "sync"]) == 0
    out = capsys.readouterr().out
    assert "up to date" in out
    assert main(["-C", str(tmp_path), "plan", "check"]) == 0
