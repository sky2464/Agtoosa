"""Direct proofs for planning helpers: plan health, plan I/O, plan report, plan rules, planning dates (DEV-272)."""

import datetime
import json
import subprocess

import pytest

from agtoosa.workflow import plan_health, plan_io, plan_report, plan_rules, planning
from agtoosa.workflow.plan_health import Factor
from agtoosa.workflow.planning import PlanError


def _repo(root):
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    (root / "f.txt").write_text("x", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "DEV-005 start work"], check=True)


def _plan_with_specs(root):
    specs = root / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-001-a.md").write_text("> **Status:** ✅ Done\n", encoding="utf-8")
    (specs / "spec-DEV-002-b.md").write_text("> **Status:** Planned\n", encoding="utf-8")
    (root / "docs" / "Master-Plan.md").write_text(
        "# Plan\n\n| ID | Title | Status |\n|---|---|---|\n"
        "| DEV-001 | A | Planned |\n| DEV-002 | B | In progress |\n| DEV-003 | C | Planned [spec](specs/missing.md) |\n"
        "| DEV-004 | D tracker only | Planned |\n",
        encoding="utf-8",
    )


def test_plan_health_parsing_and_specs(tmp_path):
    assert plan_health.parse_plan(tmp_path) == {"present": False, "rows": [], "unparsed": []}
    _plan_with_specs(tmp_path)
    plan = plan_health.parse_plan(tmp_path)
    assert plan["present"] and {r["id"] for r in plan["rows"]} == {"DEV-001", "DEV-002", "DEV-003", "DEV-004"}
    specs = plan_health._specs(tmp_path)
    assert set(specs) == {"DEV-001", "DEV-002"}
    assert plan_health._spec_status(specs["DEV-001"]) == "done"
    assert plan_health._spec_status(specs["DEV-002"]) == "planned"

    factor = Factor("n", 0.12345, "d")
    assert factor.to_dict()["value"] == 0.123 and factor.to_dict()["known"] is True
    assert Factor("n", None, "d").to_dict()["known"] is False


def test_plan_health_factors(tmp_path):
    empty = {"present": False, "rows": []}
    assert plan_health.factor_parse(empty).value is None
    assert plan_health.factor_parse({"present": True, "rows": []}).value == 0.0
    assert plan_health.factor_parse({"present": True, "rows": [1]}).value == 1.0

    _plan_with_specs(tmp_path)
    plan = plan_health.parse_plan(tmp_path)
    assert plan_health.factor_links(tmp_path, {"rows": []}).value is None
    plan["rows"][2]["links"] = ["specs/missing.md"]
    assert plan_health.factor_links(tmp_path, plan).value == 0.0
    assert plan_health.factor_orphans(tmp_path, plan).value == 1.0
    assert plan_health.factor_orphans(tmp_path / "none", plan).value is None
    assert plan_health.factor_untracked_rows(tmp_path, {"rows": []}).value is None
    untracked = plan_health.factor_untracked_rows(tmp_path, plan)
    assert untracked.value == 1.0
    plan_missing = {"rows": [{"id": "DEV-099", "links": [], "tracker_only": False}]}
    assert plan_health.factor_untracked_rows(tmp_path, plan_missing).items[0]["item"] == "DEV-099"
    consistency = plan_health.factor_consistency(tmp_path, plan)
    assert consistency.value is not None and consistency.items
    assert plan_health.factor_consistency(tmp_path, {"rows": []}).value is None
    assert plan_health.factor_evidence(tmp_path).value is None

    assert plan_health.factor_freshness(tmp_path, {"rows": []}).value is None
    assert plan_health.factor_freshness(tmp_path, plan).detail == "not a git repository"
    _repo(tmp_path)
    assert plan_health._git(tmp_path, "rev-parse", "HEAD")
    assert plan_health._git(tmp_path, "no-such-subcommand") is None
    fresh = plan_health.factor_freshness(tmp_path, plan, datetime.date.today())
    assert fresh.value is not None and fresh.items  # DEV-002 has no commit naming it
    old = plan_health.factor_freshness(tmp_path, {"rows": [{"id": "DEV-005", "status": "In progress"}]}, datetime.date.today() + datetime.timedelta(days=90))
    assert old.items and "days ago" in old.items[0]["item"]


def test_plan_io_xml_and_yaml():
    xml = (b"<Project><Tasks><Task><Name>Build it</Name><Notes>n</Notes><Duration>PT16H0M0S</Duration>"
           b"<Finish>2026-02-03T17:00:00</Finish><PercentComplete>100</PercentComplete></Task></Tasks></Project>")
    rows = plan_io._project_xml(xml)
    assert rows[0]["title"] == "Build it" and rows[0]["estimate"] == "2.0" and rows[0]["due"] == "2026-02-03" and rows[0]["status"] == "done"
    with pytest.raises(PlanError):
        plan_io._project_xml(b"<!DOCTYPE x><a/>")
    with pytest.raises(PlanError):
        plan_io._project_xml(b"<a>")

    assert plan_io._yaml({"b": [1, 2], "a": {"x": None, "y": True}, "c": "s", "d": {}, "e": []}) == (
        'a:\n  x: null\n  y: true\nb:\n  - 1\n  - 2\nc: "s"\nd: {}\ne: []')
    assert plan_io._yaml(1.5) == "1.5"


def test_plan_report_git_helpers(tmp_path):
    assert plan_report._git(tmp_path, "log") == ""
    _repo(tmp_path)
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-007-x.md").write_text("x", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "DEV-007 add spec"], check=True)
    assert plan_report._git(tmp_path, "rev-parse", "HEAD")
    found = plan_report.commits_since(tmp_path, "2000-01-01")
    assert set(found) == {"DEV-005", "DEV-007"}
    assert set(plan_report.commits_since(tmp_path, "HEAD~1")) == {"DEV-007"}
    with pytest.raises(PlanError):
        plan_report.commits_since(tmp_path, "--bad")
    assert plan_report.added_specs(tmp_path, "2000-01-01") == ["DEV-007"]
    assert plan_report.added_specs(tmp_path, "HEAD~1") == ["DEV-007"]


def test_plan_rules_validate_events_and_snapshot(tmp_path):
    ok = {"rules": [{"name": "a", "when": {"event": "task_added"}, "do": {"action": "notice"}}]}
    assert plan_rules.validate(ok) == []
    bad = {"rules": [
        {"name": "a", "when": {"event": "x"}, "do": {"action": "shell"}},
        {"name": "a", "when": {"event": "status_changed", "to": "done"}, "do": {"action": "set_status", "status": "done"}},
        {"name": "c", "when": {"event": "task_added"}, "do": {"action": "add_task"}},
        {"name": "d", "when": {"event": "status_changed"}, "do": {"action": "set_status", "status": "bogus"}},
    ]}
    errors = plan_rules.validate(bad)
    assert any("duplicate" in e for e in errors) and any("shell" in e for e in errors) and any("itself" in e for e in errors)
    assert any("unknown status" in e for e in errors)

    old = {"stories": {"DEV-001": {"status": "backlog"}}}
    new = {"stories": {"DEV-001": {"status": "done", "due": "2026-01-02"}, "DEV-002": {"status": "ready", "due": "2026-01-05"}}}
    evs = plan_rules.events(old, new, datetime.date(2026, 1, 1))
    kinds = [(e["event"], e["story"]) for e in evs]
    assert ("status_changed", "DEV-001") in kinds and ("task_added", "DEV-002") in kinds and ("due_soon", "DEV-002") in kinds
    assert plan_rules._matches({"when": {"event": "task_added"}}, {"event": "task_added"}) is True
    assert plan_rules._matches({"when": {"event": "task_added"}}, {"event": "due_soon", "left": 1}) is False
    assert plan_rules._matches({"when": {"event": "status_changed", "to": "done"}}, {"event": "status_changed", "to": "ready"}) is False
    assert plan_rules._matches({"when": {"event": "due_soon", "days": 2}}, {"event": "due_soon", "left": 2}) is True
    assert plan_rules._matches({"when": {"event": "due_soon"}}, {"event": "due_soon", "left": 9}) is False

    assert plan_rules.load_snapshot(tmp_path) == {}
    plan_rules.save_snapshot(tmp_path, {"version": 1, "stories": {}})
    assert plan_rules.load_snapshot(tmp_path)["stories"] == {}
    (tmp_path / plan_rules.SNAPSHOT).write_text("{bad", encoding="utf-8")
    assert plan_rules.load_snapshot(tmp_path) == {}


def test_planning_dates_and_changes():
    with pytest.raises(PlanError):
        planning._day("nope", "due")
    assert planning._day("2026-01-02", "due") == datetime.date(2026, 1, 2)
    friday = datetime.date(2026, 1, 2)
    plan = {"holidays": ["2026-01-06"]}
    assert planning.is_workday(friday, plan) is True
    assert planning.is_workday(datetime.date(2026, 1, 3), plan) is False
    assert planning.is_workday(datetime.date(2026, 1, 6), plan) is False
    assert planning.next_workday(friday, plan) == datetime.date(2026, 1, 5)
    assert planning.add_workdays(datetime.date(2026, 1, 3), 1, plan) == datetime.date(2026, 1, 5)
    assert planning.add_workdays(friday, 3, plan) == datetime.date(2026, 1, 7)
    assert planning._label("DEV-001", {"title": "T"}) == "DEV-001 T"
    assert planning._words({"title": "Fix the login", "tags": ["auth"]}) == {"fix", "the", "login", "#auth"}
    assert planning.parse_change("DEV-123=5d") == {"kind": "slip", "story": "DEV-123", "days": 5.0}
    with pytest.raises(PlanError):
        planning.parse_change("nonsense")
