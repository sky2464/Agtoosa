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


def test_finished_story_derives_actual_working_days_from_evidence(tmp_path):
    # DEV-288 AC-3
    write_master_plan(tmp_path, [("DEV-001", "Done one")])
    evidence = "\n## Evidence\n\n- 2026-12-18 Task 1.1: green\n- 2026-12-22 Task 1.2: green\n"
    write_spec(tmp_path, "DEV-001", "Done one", status="Done", extra=evidence)
    plan_sync.sync(tmp_path)
    story = pl.load(tmp_path)["stories"]["DEV-001"]
    # Fri 18, Mon 21, Tue 22
    assert story["actual"] == 3 and story["origins"]["actual"] == "derived"
    # A plan holiday inside the span is not a working day.
    plan = pl.load(tmp_path)
    plan["holidays"] = ["2026-12-21"]
    pl.save(tmp_path, plan)
    plan_sync.sync(tmp_path)
    assert pl.load(tmp_path)["stories"]["DEV-001"]["actual"] == 2


def test_derived_actual_updates_with_evidence_but_person_value_wins(tmp_path):
    # DEV-288 AC-3
    evidence = "\n## Evidence\n\n- 2026-12-18 Task 1.1: green\n"
    write_master_plan(tmp_path, [("DEV-001", "Done one")])
    write_spec(tmp_path, "DEV-001", "Done one", status="Done", extra=evidence)
    plan_sync.sync(tmp_path)
    assert pl.load(tmp_path)["stories"]["DEV-001"]["actual"] == 1
    evidence = "\n## Evidence\n\n- 2026-12-18 Task 1.1: green\n- 2026-12-22 Task 1.2: green\n"
    write_spec(tmp_path, "DEV-001", "Done one", status="Done", extra=evidence)
    plan_sync.sync(tmp_path)
    assert pl.load(tmp_path)["stories"]["DEV-001"]["actual"] == 3
    assert main(["-C", str(tmp_path), "plan", "set", "DEV-001", "actual=9"]) == 0
    write_spec(tmp_path, "DEV-001", "Done one", status="Done", extra=evidence + "- 2026-12-24 Task 1.3: green\n")
    plan_sync.sync(tmp_path)
    story = pl.load(tmp_path)["stories"]["DEV-001"]
    assert story["actual"] == 9 and story["origins"]["actual"] == "person"


def test_direct_actual_edit_and_manual_plan_are_preserved(tmp_path):
    evidence = "\n## Evidence\n\n- 2026-12-18 Task 1.1: green\n- 2026-12-22 Task 1.2: green\n"
    write_master_plan(tmp_path, [("DEV-001", "Done one"), ("DEV-002", "Done two")])
    write_spec(tmp_path, "DEV-001", "Done one", status="Done", extra=evidence)
    write_spec(tmp_path, "DEV-002", "Done two", status="Done", extra=evidence)
    plan = pl.empty()
    plan["stories"]["DEV-002"] = {"title": "Done two", "status": "done", "actual": 8}
    pl.save(tmp_path, plan)
    plan_sync.sync(tmp_path)
    stories = pl.load(tmp_path)["stories"]
    assert stories["DEV-001"]["actual"] == 3 and stories["DEV-001"]["origins"]["actual"] == "derived"
    assert stories["DEV-002"]["actual"] == 8 and stories["DEV-002"]["origins"]["actual"] == "person"
    data = pl.load(tmp_path)
    data["stories"]["DEV-001"]["actual"] = 7
    pl.save(tmp_path, data)
    plan_sync.sync(tmp_path)
    story = pl.load(tmp_path)["stories"]["DEV-001"]
    assert story["actual"] == 7 and story["origins"]["actual"] == "person"


def test_open_story_gets_no_derived_actual(tmp_path):
    write_master_plan(tmp_path, [("DEV-001", "Open")])
    write_spec(tmp_path, "DEV-001", "Open", status="In Progress",
               extra="\n## Evidence\n\n- 2026-12-18 Task 1.1: green\n")
    plan_sync.sync(tmp_path)
    assert "actual" not in pl.load(tmp_path)["stories"]["DEV-001"]


def test_cli_spec_approve_triggers_plan_sync(tmp_path, capsys):
    # DEV-288 AC-2
    from agtoosa.workflow import spec_authoring as sa

    sid = sa.create(tmp_path, "Approve sync", quick=True)["story"]
    assert main(["-C", str(tmp_path), "spec", "approve", sid, "--by", "me"]) == 0
    capsys.readouterr()
    plan = pl.load(tmp_path)
    assert plan["stories"][sid]["status"] == "ready"
    log = (tmp_path / ".agtoosa" / "plan-sync.log.jsonl").read_text(encoding="utf-8")
    assert '"trigger": "approve"' in log


def _git_repo(root):
    import subprocess
    for args in (["init", "-q"], ["config", "user.email", "t@example.com"], ["config", "user.name", "t"]):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def _build_fixture(tmp_path):
    from agtoosa.security import approvals

    _git_repo(tmp_path)
    write_master_plan(tmp_path, [("DEV-001", "Build sync")])
    path = write_spec(tmp_path, "DEV-001", "Build sync")
    approvals.create(tmp_path, "DEV-001", "spec", path, "tester")
    return path


def test_cli_build_done_triggers_plan_sync(tmp_path, capsys):
    # DEV-288 AC-2
    import subprocess
    import sys

    _build_fixture(tmp_path)
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(tmp_path), "commit", "-qm", "init"], check=True, capture_output=True)
    (tmp_path / "notes.txt").write_text("one\n", encoding="utf-8")  # code would need a task that names it
    subprocess.run(["git", "-C", str(tmp_path), "add", "notes.txt"], check=True, capture_output=True)
    code = f'{sys.executable} -c "raise SystemExit(0)"'
    assert main(["-C", str(tmp_path), "build", "DEV-001", "--done", "--test", code]) == 0
    capsys.readouterr()
    assert pl.load(tmp_path)["stories"]["DEV-001"]["title"] == "Build sync"
    log = (tmp_path / ".agtoosa" / "plan-sync.log.jsonl").read_text(encoding="utf-8")
    assert '"trigger": "build"' in log


def test_cli_dispatch_triggers_plan_sync(tmp_path, monkeypatch):
    # DEV-288 AC-2
    from types import SimpleNamespace
    from agtoosa.cli import build_cmd as bc

    write_master_plan(tmp_path, [("DEV-001", "Dispatch sync")])
    write_spec(tmp_path, "DEV-001", "Dispatch sync")
    class FakeDispatcher:
        def __init__(self, *a, **k):
            pass
        def run(self):
            return {"runs": [], "not_dispatched": [], "open_tasks": [], "branch": "b", "needs_human": False}
    monkeypatch.setattr(bc.dp, "load_config", lambda root: {})
    monkeypatch.setattr(bc.dp, "adapter_from", lambda cfg, agent: SimpleNamespace(name="fake"))
    monkeypatch.setattr(bc.dp, "fallbacks_from", lambda cfg, name: [])
    monkeypatch.setattr(bc.dp, "settings_from", lambda cfg, test, par: None)
    monkeypatch.setattr(bc.dp, "Dispatcher", FakeDispatcher)
    args = SimpleNamespace(done=False, expedite=False, json=True, story="DEV-001", test="", parallel=None, agent=None)
    assert bc.cmd_dispatch(args, tmp_path) == 0
    assert pl.load(tmp_path)["stories"]["DEV-001"]["title"] == "Dispatch sync"


def test_ship_triggers_plan_sync(tmp_path, monkeypatch):
    # DEV-288 AC-2
    from types import SimpleNamespace
    from agtoosa.cli import phase_cmds
    from agtoosa.workflow import ship_phase as sp

    write_master_plan(tmp_path, [("DEV-001", "Ship sync")])
    write_spec(tmp_path, "DEV-001", "Ship sync", status="Done")
    monkeypatch.setattr(sp, "release", lambda root, story, version=None: {
        "heading": "## Unreleased", "archived_to": "docs/archive/specs/x.md", "plan_updated": True, "warnings": []})
    args = SimpleNamespace(story="DEV-001", release=True, release_version=None, deploy=False, json=False, extra=None)
    assert phase_cmds.cmd_ship_phase(args, tmp_path) == 0
    assert pl.load(tmp_path)["stories"]["DEV-001"]["title"] == "Ship sync"
    log = (tmp_path / ".agtoosa" / "plan-sync.log.jsonl").read_text(encoding="utf-8")
    assert '"trigger": "ship"' in log


def test_sync_failure_is_reported_and_never_blocks_approve(tmp_path, capsys, monkeypatch):
    # DEV-288 AC-2
    from agtoosa.workflow import spec_authoring as sa

    monkeypatch.setattr(plan_sync, "sync", lambda *a, **k: (_ for _ in ()).throw(pl.PlanError("boom")))
    sid = sa.create(tmp_path, "Failure path", quick=True)["story"]
    assert main(["-C", str(tmp_path), "spec", "approve", sid, "--by", "me"]) == 0
    captured = capsys.readouterr()
    assert "Plan sync failed (approve)" in captured.err and "boom" in captured.err
    assert "approved and build-ready" in captured.out
    log = (tmp_path / ".agtoosa" / "plan-sync.log.jsonl").read_text(encoding="utf-8")
    assert '"outcome": "failed"' in log


def test_sync_failure_is_reported_and_never_blocks_ship(tmp_path, capsys, monkeypatch):
    from types import SimpleNamespace
    from agtoosa.cli import phase_cmds
    from agtoosa.workflow import ship_phase as sp

    monkeypatch.setattr(plan_sync, "sync", lambda *a, **k: (_ for _ in ()).throw(pl.PlanError("boom")))
    monkeypatch.setattr(sp, "release", lambda root, story, version=None: {
        "heading": "## Unreleased", "archived_to": "docs/archive/specs/x.md", "plan_updated": True, "warnings": []})
    args = SimpleNamespace(story="DEV-001", release=True, release_version=None, deploy=False, json=False, extra=None)
    assert phase_cmds.cmd_ship_phase(args, tmp_path) == 0
    captured = capsys.readouterr()
    assert "Plan sync failed (ship)" in captured.err and "shipped" in captured.out
