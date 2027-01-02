"""agtoosa next: one-phase lifecycle router (DEV-225)."""

import json
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.review.intelligence import DriftFinding, DriftReport
from agtoosa.workflow import next_router
from agtoosa.workflow.review_record import record_review, review_state
from agtoosa.graph.store import GraphStore


def spec(root: Path, sid: str, title: str, status="Planned", criteria=1, tasks=()):
    d = root / "docs" / "specs"
    d.mkdir(parents=True, exist_ok=True)
    lines = [f"# {sid}: {title}", "", f"> **Status:** {status}", "", "## Acceptance Criteria"]
    lines += [f"- **AC-{i}**: criterion {i}" for i in range(1, criteria + 1)]
    lines += ["", "## Tasks"]
    for i, done in enumerate(tasks, 1):
        lines.append(f"- [{'x' if done else ' '}] **Task {i}.1**: step {i}")
    (d / f"spec-{sid}-{title.lower().replace(' ', '-')}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plan(root: Path, rows):
    out = ["# Master Plan", "", "## Next Development Queue", "", "### Wave 1", "",
           "| # | Story | Title | Issue | Spec |", "|---|---|---|---|---|"]
    out += [f"| {i} | {sid} | {title} | #1 | x |" for i, (sid, title) in enumerate(rows, 1)]
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "Master-Plan.md").write_text("\n".join(out) + "\n", encoding="utf-8")


def graph(root: Path, verdict=None, findings=0) -> GraphStore:
    store = GraphStore(root / ".agtoosa" / "graph.db")
    if verdict:
        record_review(store, root, DriftReport(verdict, [DriftFinding("ERROR", "CYCLE", "loop", "a.py")] * findings))
    return store


def snapshot(root: Path):
    return sorted((str(p.relative_to(root)), p.stat().st_mtime_ns, p.stat().st_size)
                  for p in root.rglob("*") if p.is_file())


def test_picks_the_right_story_and_phase_with_three_stories(tmp_path):
    spec(tmp_path, "DEV-901", "Finished work", status="Completed", tasks=[True])
    spec(tmp_path, "DEV-902", "Half built", tasks=[True, False, False])
    spec(tmp_path, "DEV-903", "Not started", tasks=[False])
    plan(tmp_path, [("DEV-903", "Not started"), ("DEV-902", "Half built")])
    d = next_router.decide(tmp_path)
    assert (d.story.id, d.phase) == ("DEV-902", "build")  # in-progress beats queue order
    assert "2 task(s) open" in d.reason
    assert "BUILD" in d.banner() and "DEV-902" in d.banner()


def test_queue_order_then_number_when_nothing_is_in_progress(tmp_path):
    spec(tmp_path, "DEV-910", "Older", tasks=[False])
    spec(tmp_path, "DEV-911", "Queued second", tasks=[False])
    spec(tmp_path, "DEV-912", "Queued first", tasks=[False])
    plan(tmp_path, [("DEV-912", "Queued first"), ("DEV-911", "Queued second")])
    assert next_router.decide(tmp_path).story.id == "DEV-912"


def test_tracker_only_queue_row_routes_to_spec(tmp_path):
    plan(tmp_path, [("DEV-920", "Not written yet")])
    d = next_router.decide(tmp_path)
    assert (d.phase, d.story.id, d.story.has_spec) == ("spec", "DEV-920", False)


def test_spec_without_criteria_or_tasks_routes_to_spec(tmp_path):
    spec(tmp_path, "DEV-930", "No criteria", criteria=0, tasks=[False])
    assert next_router.decide(tmp_path, story_id="DEV-930").phase == "spec"
    spec(tmp_path, "DEV-931", "No tasks", criteria=1, tasks=[])
    assert next_router.decide(tmp_path, story_id="DEV-931").phase == "spec"


def test_all_tasks_done_routes_review_then_ship_only_when_approved(tmp_path):
    spec(tmp_path, "DEV-940", "Built", tasks=[True, True])
    assert next_router.decide(tmp_path, None).phase == "graph"
    store = graph(tmp_path)
    d = next_router.decide(tmp_path, store)
    assert (d.phase, d.command) == ("review", ["review"])
    d = next_router.decide(tmp_path, graph(tmp_path, "APPROVED"))
    assert (d.phase, d.command) == ("ship", ["ship", "DEV-940"])


def test_blocked_review_never_routes_to_ship(tmp_path):
    spec(tmp_path, "DEV-950", "Built", tasks=[True])
    for verdict in ("WARNING", "BLOCKED"):  # DEV-430 AC-3
        d = next_router.decide(tmp_path, graph(tmp_path, verdict, 3))
        assert d.phase == "fix", verdict
        assert d.command is None
        assert "3 finding(s)" in d.reason


def test_a_changed_index_or_commit_asks_for_a_new_review(tmp_path):
    # DEV-430 AC-1 AC-2
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=tmp_path, check=True,
                       capture_output=True)
    spec(tmp_path, "DEV-951", "Built", tasks=[True])
    (tmp_path / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "first")
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    assert next_router.decide(tmp_path, graph(tmp_path, "APPROVED")).phase == "ship"
    (tmp_path / "a.py").write_text("x = 2\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    step = next_router.decide(tmp_path, graph(tmp_path))
    assert (step.phase, step.command) == ("review", ["review"]) and "changed after" in step.reason
    assert next_router.decide(tmp_path, graph(tmp_path, "BLOCKED", 1)).phase == "fix"
    assert next_router.decide(tmp_path, graph(tmp_path, "APPROVED")).phase == "ship"
    git("commit", "-qam", "second")
    assert next_router.decide(tmp_path, graph(tmp_path)).phase == "review"


def test_a_review_saved_by_an_older_version_is_not_enough_to_ship(tmp_path):
    # DEV-430 AC-1 AC-2
    spec(tmp_path, "DEV-952", "Built", tasks=[True])
    store = graph(tmp_path)
    store.set_metadata("last_review_verdict", "APPROVED")
    step = next_router.decide(tmp_path, store)
    assert step.phase == "review" and "cannot be checked" in step.reason


def test_studio_and_next_share_one_review_status():
    # DEV-430 AC-4
    from agtoosa.workflow import project_state, studio_data
    assert studio_data.review_record.review_state is next_router.review_record.review_state is review_state
    assert not hasattr(project_state, "review_state")


def test_idle_when_everything_is_done(tmp_path):
    spec(tmp_path, "DEV-960", "Done", status="✅ Done", tasks=[True])
    d = next_router.decide(tmp_path)
    assert d.phase == "idle" and d.story is None


def test_works_from_files_alone_without_graph_or_network(tmp_path):
    spec(tmp_path, "DEV-970", "Offline", tasks=[False])
    plan(tmp_path, [("DEV-970", "Offline")])
    assert next_router.decide(tmp_path, None).phase == "build"


def test_dry_run_changes_nothing_on_disk(tmp_path, capsys):
    spec(tmp_path, "DEV-980", "Built", tasks=[True])
    plan(tmp_path, [("DEV-980", "Built")])
    graph(tmp_path, "APPROVED")
    before = snapshot(tmp_path)
    assert main(["-C", str(tmp_path), "next", "dry"]) == 0
    assert "dry run" in capsys.readouterr().out
    assert snapshot(tmp_path) == before


def test_json_output_and_pick(tmp_path, capsys):
    spec(tmp_path, "DEV-990", "Pick me", tasks=[False])
    assert main(["-C", str(tmp_path), "next", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["phase"] == "build" and data["story"] == "DEV-990" and data["command"] is None
    assert main(["-C", str(tmp_path), "next", "pick", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["candidates"][0]["story"] == "DEV-990"


def test_run_executes_exactly_one_phase(tmp_path, capsys):
    spec(tmp_path, "DEV-995", "Built", tasks=[True])
    graph(tmp_path, "APPROVED")
    calls = []
    def spy(argv):
        calls.append(argv)
        return 0

    from agtoosa.cli.next_cmd import cmd_next
    from types import SimpleNamespace
    assert cmd_next(SimpleNamespace(mode=None, story=None, json=False, limit=10), tmp_path, run=spy) == 0
    assert calls == [["-C", str(tmp_path), "ship", "DEV-995"]]


def test_backlogged_story_is_never_picked_but_can_be_named(tmp_path):
    spec(tmp_path, "DEV-961", "Parked", status="Backlog (owner-gated)", tasks=[True, False])
    spec(tmp_path, "DEV-962", "Active", tasks=[False])
    assert next_router.decide(tmp_path).story.id == "DEV-962"
    assert next_router.decide(tmp_path, story_id="DEV-961").story.id == "DEV-961"
    (tmp_path / "docs" / "specs" / "spec-DEV-962-active.md").unlink()
    assert next_router.decide(tmp_path).phase == "idle"


def test_epics_are_not_routable(tmp_path):
    d = tmp_path / "docs" / "specs"
    d.mkdir(parents=True)
    (d / "epic-001-x.md").write_text("# EPIC-001: Big thing\n\n> **Status:** Planned\n\n- **AC-1**: x\n", encoding="utf-8")
    assert next_router.decide(tmp_path).phase == "idle"


@pytest.mark.parametrize("tributary", ["fix", "test", "docs"])
def test_tributary_routes_to_its_phase(tmp_path, capsys, tributary):
    spec(tmp_path, "DEV-996", "Tributary work", tasks=[False])
    plan(tmp_path, [("DEV-996", "Tributary work")])
    assert next_router.decide(tmp_path, tributary=tributary).phase == tributary
    assert main(["-C", str(tmp_path), "next", tributary, "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["phase"] == tributary and data["story"] == "DEV-996"
    assert main(["-C", str(tmp_path), "next", tributary]) == 0
    output = capsys.readouterr().out
    assert tributary.upper() in output and "DEV-996" in output


def test_dry_prints_right_story_and_phase_for_three_stories(tmp_path, capsys):
    spec(tmp_path, "DEV-901", "Finished work", status="Completed", tasks=[True])
    spec(tmp_path, "DEV-902", "Half built", tasks=[True, False])
    spec(tmp_path, "DEV-903", "Not started", tasks=[False])
    plan(tmp_path, [("DEV-903", "Not started"), ("DEV-902", "Half built")])
    assert main(["-C", str(tmp_path), "next", "dry", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert (data["story"], data["phase"], data["dry"]) == ("DEV-902", "build", True)


def test_pick_lists_wave_and_has_spec_fields(tmp_path, capsys):
    spec(tmp_path, "DEV-991", "Spec story", tasks=[False])
    plan(tmp_path, [("DEV-991", "Spec story"), ("DEV-992", "Only in queue")])
    assert main(["-C", str(tmp_path), "next", "pick", "--json"]) == 0
    candidates = json.loads(capsys.readouterr().out)["candidates"]
    by_id = {row["story"]: row for row in candidates}
    assert by_id["DEV-991"]["wave"] == 1 and by_id["DEV-991"]["has_spec"] is True
    assert by_id["DEV-992"]["wave"] == 1 and by_id["DEV-992"]["has_spec"] is False
    assert main(["-C", str(tmp_path), "next", "pick"]) == 0
    output = capsys.readouterr().out
    assert "wave 1" in output and "no spec yet" in output


def test_a_planned_story_without_a_spec_is_the_next_step_when_nothing_else_is_open(tmp_path):
    # DEV-426 AC-4
    (tmp_path / "docs" / "plan").mkdir(parents=True)
    (tmp_path / "docs" / "plan" / "plan.json").write_text(
        json.dumps({"version": 1, "stories": {"DEV-007": {"title": "Later", "status": "backlog"}}}), encoding="utf-8")
    spec(tmp_path, "DEV-001", "Done", status="Done", tasks=[True])
    step = next_router.decide(tmp_path)
    assert (step.phase, step.story.id) == ("spec", "DEV-007")
    assert "no spec yet" in step.reason
