"""One shared project snapshot and one work order per task (DEV-289)."""

import json
import subprocess
import sys
from pathlib import Path
from unittest import mock

import pytest

from agtoosa.cli.main import main
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.security import approvals
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import project_state, ship_phase, work_order
from agtoosa.workflow.agent_adapters import FakeAdapter

SPEC = """# DEV-988: Widget counter

> **Status:** Build-ready

## 2. Acceptance Criteria

- **AC-1**: widgets count correctly
- **AC-2**: reports stay unchanged

## 3. Tasks

- [ ] **Task 1.1**: change `pkg/widgets.py` so count_widgets handles an empty list (AC-1).
- [ ] **Task 1.2**: leave the report alone (AC-2).
"""


@pytest.fixture
def workspace(tmp_path):
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-988-widget-counter.md").write_text(SPEC, encoding="utf-8")
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "pkg" / "widgets.py").write_text(
        'def count_widgets(items):\n    """Count widgets in a list."""\n    return len(items)\n', encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_widgets.py").write_text(
        "from pkg.widgets import count_widgets\n\n\n"
        "def test_count_widgets():\n    assert count_widgets([1, 2]) == 2\n", encoding="utf-8")
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(tmp_path, store, clean=True)
    return tmp_path, store


def test_work_order_joins_story_task_criteria_context_tests_role_budget_and_command(workspace):
    # DEV-289 AC-1
    root, store = workspace
    order = work_order.build(root, store=store)
    assert order["story"] == "DEV-988"
    assert order["task"]["id"] == "1.1" and "count_widgets" in order["task"]["text"]
    assert [ac["id"] for ac in order["criteria"]] == ["AC-1"]
    context = order["context"]
    assert context["compiled"] is True and context["pack"] and context["tokens"] > 0
    assert context["certified_ratio"] is not None and 0.0 <= context["certified_ratio"] <= 1.0
    assert any(t["path"] == "tests/test_widgets.py" for t in order["tests"])
    assert order["role"]["role"] == "builder" and order["role"]["tier"] == "standard"
    assert order["budget"]["limit_tokens"] == 6000 and order["budget"]["used_tokens"] > 0
    assert order["budget"]["used_tokens"] <= order["budget"]["limit_tokens"]
    assert order["budget"]["excluded"] == []
    assert order["completion_command"] == (
        'agtoosa build DEV-988 --done --test "pytest tests/test_widgets.py"')
    assert "approve" not in order["completion_command"]


def test_work_order_uses_configured_slice_budget_and_named_task(workspace):
    root, store = workspace
    (root / ".agtoosa" / "budget.json").write_text(json.dumps({"slice": 1234}), encoding="utf-8")
    order = work_order.build(root, story_id="DEV-988", store=store, task_id="1.2")
    assert order["task"]["id"] == "1.2"
    assert [ac["id"] for ac in order["criteria"]] == ["AC-2"]
    assert order["budget"]["limit_tokens"] == 1234


def test_tight_budget_fits_the_whole_work_order_and_lists_what_was_left_out(workspace):
    # DEV-289 AC-2
    root, store = workspace
    (root / ".agtoosa" / "budget.json").write_text(json.dumps({"slice": 500}), encoding="utf-8")
    order = work_order.build(root, store=store)
    assert order["budget"]["used_tokens"] <= 500
    assert order["story"] == "DEV-988" and order["task"]["id"] == "1.1"
    assert order["role"]["role"] == "builder" and order["completion_command"]
    excluded = order["budget"]["excluded"]
    assert excluded and all(e["reason"] == "over the slice budget" for e in excluded)
    assert [e["section"] for e in excluded] == ["context"] and order["context"]["pack"] is None


def test_budget_too_small_for_a_work_order_is_an_error(workspace):
    root, store = workspace
    (root / ".agtoosa" / "budget.json").write_text(json.dumps({"slice": 40}), encoding="utf-8")
    with pytest.raises(work_order.WorkOrderError):
        work_order.build(root, store=store)


def test_work_order_without_graph_is_still_useful(workspace):
    root, _ = workspace
    (root / ".agtoosa" / "graph.db").unlink()
    order = work_order.build(root)
    assert order["story"] == "DEV-988" and order["task"]["id"] == "1.1"
    assert order["context"] == {"target": "DEV-988", "pack": None, "tokens": None,
                                "certified_ratio": None, "compiled": False}
    assert order["tests"] == []
    assert order["completion_command"].startswith("agtoosa build DEV-988 --done --test ")


def test_render_prompt_marks_repository_text_untrusted(workspace):
    root, store = workspace
    order = work_order.build(root, store=store)
    prompt = work_order.render_prompt(order)
    assert '<untrusted source="task">' in prompt
    assert '<untrusted source="context">' in prompt
    assert order["completion_command"] in prompt


def test_next_json_returns_the_work_order(workspace, capsys):
    # DEV-289 AC-1
    root, _ = workspace
    assert main(["-C", str(root), "next", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["phase"] == "build" and data["story"] == "DEV-988"
    assert data["work_order"]["task"]["id"] == "1.1"
    assert data["work_order"]["context"]["certified_ratio"] is not None


def test_snapshot_holds_next_step_graph_plan_runs_and_waiting_without_graph(tmp_path):
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-989-one.md").write_text(SPEC.replace("DEV-988", "DEV-989"), encoding="utf-8")
    snap = project_state.snapshot(tmp_path)
    assert snap["schema"] == project_state.SCHEMA
    assert snap["next"]["phase"] == "build" and snap["next"]["story"] == "DEV-989"
    assert snap["graph"]["built"] is False and snap["graph"]["healthy"] is None
    assert "score" in snap["plan"] and "factors" in snap["plan"]
    assert snap["runs"]["active"] == {} and snap["runs"]["recent"] == []
    assert snap["runs"]["queue"]["paused"] is False
    assert snap["waiting"] == []


def test_real_agent_run_evidence_is_checked_in():
    # DEV-289 AC-9: one small story was run with a real coding agent; pass or fail is recorded.
    evidence = Path(__file__).resolve().parent.parent / "docs" / "evidence" / "dev-289-real-agent-run.json"
    data = json.loads(evidence.read_text(encoding="utf-8"))
    assert data["result"] in ("passed", "failed")
    assert data["agent"] and data["model"] and data["story"]
    assert isinstance(data["tokens"], int) and data["tokens"] >= 0
    assert isinstance(data["duration_seconds"], (int, float)) and data["duration_seconds"] >= 0
    assert data["pack_hit_share"] is None or 0.0 <= data["pack_hit_share"] <= 1.0


def test_snapshot_reads_graph_runs_and_waiting_cards(workspace):
    root, store = workspace
    store.set_metadata("last_review_verdict", "APPROVED")
    runs = root / ".agtoosa" / "runs" / "active.json"
    runs.parent.mkdir(parents=True, exist_ok=True)
    runs.write_text(json.dumps({"story": "DEV-988", "pid": 7, "runs": {"T1.1": "running"}}), encoding="utf-8")
    (root / ".agtoosa" / "runs.jsonl").write_text(
        json.dumps({"id": "run-1", "status": "passed"}) + "\n" + "{not json}\n", encoding="utf-8")
    pending = root / ".agtoosa" / "project-manager" / "pending"
    pending.mkdir(parents=True, exist_ok=True)
    (pending / "dispatch-DEV-988.json").write_text(
        json.dumps({"action": "dispatch", "target": "DEV-988", "question": "stopped"}), encoding="utf-8")
    snap = project_state.snapshot(root)
    assert snap["graph"]["built"] is True and snap["graph"]["healthy"] is True
    assert snap["graph"]["stats"]["total_nodes"] > 0
    assert snap["graph"]["review"] == {"verdict": "APPROVED", "findings": None}
    assert snap["runs"]["active"]["story"] == "DEV-988"
    assert [r["id"] for r in snap["runs"]["recent"]] == ["run-1"]
    assert snap["waiting"][0]["action"] == "dispatch"


def test_next_auto_cli_routes_to_dispatch_and_prints_approval_and_draft(tmp_path, capsys, monkeypatch):
    # DEV-289 AC-8
    calls = []

    def fake_auto(root, story, test_command="", parallel=None, agent=None, emit=None):
        calls.append((story, test_command, parallel, agent))
        if emit:
            emit("Approval: DEV-950 approved by Navid (made by terminal)")
        return {"runs": [{"unit": "T1.1", "status": "passed", "attempts": 1, "tokens": 12}],
                "readiness": [], "draft_pr": ".agtoosa/runs/DEV-950-pr.md",
                "stopped_at": "agtoosa/story/DEV-950", "needs_human": False}

    monkeypatch.setattr(dp, "auto", fake_auto)
    assert main(["-C", str(tmp_path), "next", "auto", "--story", "DEV-950", "--test", "pytest -q"]) == 0
    out = capsys.readouterr().out
    assert calls == [("DEV-950", "pytest -q", None, None)]
    assert "made by terminal" in out and "Draft PR text" in out and "nothing was pushed" in out


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def _auto_repo(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    _git(root, "init", "-q", "-b", "main")
    _git(root, "config", "user.name", "Test")
    _git(root, "config", "user.email", "test@example.invalid")
    spec_dir = root / "docs" / "specs"
    spec_dir.mkdir(parents=True)
    spec_path = spec_dir / "spec-DEV-950-auto.md"
    spec_path.write_text(
        "# DEV-950: Auto story\n\n> **Status:** Build-ready\n\n## 2. Acceptance Criteria\n\n"
        "- **AC-1**: files exist\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: make `one.txt`\n", encoding="utf-8")
    (root / "check.py").write_text("import pathlib, sys\nsys.exit(1 if list(pathlib.Path('.').glob('*.broken')) else 0)\n",
                                   encoding="utf-8")
    (root / ".gitignore").write_text(".agtoosa/\n__pycache__/\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-q", "-m", "start")
    approvals.create(root, "DEV-950", "spec", spec_path, "Navid", made_by="terminal")
    return root, spec_path


def test_next_auto_runs_dispatcher_readiness_and_draft_pr_without_pushing_or_merging(tmp_path, monkeypatch):
    # DEV-289 AC-3
    monkeypatch.setattr(approvals, "_key_path", lambda: tmp_path / "key")
    root, _ = _auto_repo(tmp_path)
    for name in ("release", "deploy"):
        monkeypatch.setattr(ship_phase, name, lambda *a, **k: (_ for _ in ()).throw(AssertionError(name)))
    real_git = dp._git
    calls = []

    def recording_git(cwd, *args):
        calls.append(args[0] if args else "")
        return real_git(cwd, *args)

    monkeypatch.setattr(dp, "_git", recording_git)

    def adapter_run(request):
        (request.worktree / "one.txt").write_text("one", encoding="utf-8")

    events = []
    adapter = FakeAdapter(adapter_run)
    head = _git(root, "rev-parse", "main").strip()
    result = dp.auto(root, story="DEV-950", adapter=adapter, settings=dp.Settings(test_command=f"{sys.executable} check.py"),
                     context_for=lambda story, unit: "", gate=lambda tree, timeout: (True, "ok"), emit=events.append)
    assert events and "made by terminal" in events[0]
    assert result["runs"][0]["status"] == "passed"
    assert result["branch"] == result["stopped_at"] == "agtoosa/story/DEV-950"
    assert _git(root, "rev-parse", "main").strip() == head
    assert not any(c in calls for c in ("push", "fetch", "pull"))
    assert result["pushed"] is False and result["merged"] is False
    assert result["released"] is False and result["deployed"] is False
    assert isinstance(result["readiness"], list)
    draft = root / result["draft_pr"]
    assert draft.is_file()
    text = draft.read_text(encoding="utf-8")
    assert "DEV-950" in text and "agtoosa/story/DEV-950" in text
    assert "A person opens the pull request" in text and "did not push" in text
    assert "- [x] **Task 1.1**" in _git(root, "show", "agtoosa/story/DEV-950:docs/specs/spec-DEV-950-auto.md")
