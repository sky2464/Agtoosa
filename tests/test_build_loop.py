"""Build loop and task capture (DEV-228)."""

import json
import subprocess
import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.security import approvals
from agtoosa.workflow import build_loop as bl

GREEN = f'{sys.executable} -c "raise SystemExit(0)"'
RED = f'{sys.executable} -c "print(\'boom\'); raise SystemExit(1)"'


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/spec-DEV-001-x.md").write_text(
        "# DEV-001: X\n\n> **Status:** Build-ready\n\n## Tasks\n\n- [ ] **Task 1.1**: first slice\n- [ ] **Task 1.2**: second slice\n", encoding="utf-8")
    (tmp_path / "docs/Master-Plan.md").write_text("# Plan\n\n## Stories\n\n| Story | Title | Status | Spec |\n|---|---|---|---|\n| DEV-001 | X | Planned | x |\n", encoding="utf-8")
    approvals.create(tmp_path, "DEV-001", "spec", tmp_path / "docs/specs/spec-DEV-001-x.md", "tester")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    return tmp_path


def stage(root, name="a.py", text="x = 1\n"):
    (root / name).write_text(text, encoding="utf-8")
    git(root, "add", name)


def spec_text(root):
    return (root / "docs/specs/spec-DEV-001-x.md").read_text(encoding="utf-8")


def test_each_completed_task_gets_a_commit_and_a_recorded_result(repo):
    stage(repo)
    res = bl.complete_task(repo, "DEV-001", GREEN)
    assert (res["task"], res["done"], res["total"]) == ("Task 1.1", 1, 2)
    assert git(repo, "log", "-1", "--format=%s").strip() == "DEV-001: first slice"
    assert set(git(repo, "show", "--name-only", "--format=", "HEAD").split()) == {
        "a.py", "docs/Master-Plan.md", "docs/specs/spec-DEV-001-x.md"}
    assert "- [x] **Task 1.1**" in spec_text(repo) and "passed (exit 0)" in spec_text(repo)
    assert "In progress (1/2)" in (repo / "docs/Master-Plan.md").read_text(encoding="utf-8")
    stage(repo, "b.py")
    bl.complete_task(repo, "DEV-001", GREEN)
    assert spec_text(repo).count("passed (exit 0)") == 2
    assert "Tasks complete" in (repo / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert bl.next_task(repo, "DEV-001")["task"] is None


def test_red_tests_stop_and_leave_a_resumable_state(repo):
    stage(repo)
    before = (spec_text(repo), git(repo, "rev-parse", "HEAD"))
    with pytest.raises(bl.BuildError, match="tests are red"):
        bl.complete_task(repo, "DEV-001", RED)
    assert (spec_text(repo), git(repo, "rev-parse", "HEAD")) == before
    assert bl.next_task(repo, "DEV-001")["task"] == "Task 1.1"


def test_failed_commit_rolls_the_tick_back(repo):
    hook = repo / ".git/hooks/pre-commit"
    hook.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    hook.chmod(0o755)
    stage(repo)
    before = spec_text(repo)
    with pytest.raises(bl.BuildError, match="commit failed"):
        bl.complete_task(repo, "DEV-001", GREEN)
    assert spec_text(repo) == before


def test_refusals(repo):
    with pytest.raises(bl.BuildError, match="stage the files"):
        bl.complete_task(repo, "DEV-001", GREEN)
    stage(repo)
    with pytest.raises(bl.BuildError, match="test command is required"):
        bl.complete_task(repo, "DEV-001", "")
    stage(repo, ".env", "K=1\n")
    with pytest.raises(bl.BuildError, match="sensitive"):
        bl.complete_task(repo, "DEV-001", GREEN)
    with pytest.raises(bl.BuildError):
        bl.next_task(repo, "../etc")


def test_unapproved_story_needs_expedite(repo):
    p = repo / "docs/specs/spec-DEV-001-x.md"
    p.write_text(spec_text(repo).replace("Build-ready", "Planned"), encoding="utf-8")
    stage(repo)
    with pytest.raises(bl.BuildError, match="not build-ready"):
        bl.complete_task(repo, "DEV-001", GREEN)
    assert bl.complete_task(repo, "DEV-001", GREEN, expedite=True)["done"] == 1


def test_task_add_writes_well_formed_rows(repo, capsys):
    assert main(["-C", str(repo), "task", "add", "Fix", "a|b", "--type", "bug", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["task"] == "TASK-001"
    assert bl.add_task(repo, "second")["task"] == "TASK-002"
    plan = (repo / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert plan.count("## Tasks") == 1 and "| TASK-001 | bug | Fix a/b | Queued |" in plan
    assert main(["-C", str(repo), "task", "add", "--json"]) == 1


def test_cli_story_loop_and_graph_build_alias(repo, capsys):
    assert main(["-C", str(repo), "build", "DEV-001"]) == 0
    assert "Task 1.1" in capsys.readouterr().out
    stage(repo)
    assert main(["-C", str(repo), "build", "DEV-001", "--done", "--test", GREEN, "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["done"] == 1
    assert main(["-C", str(repo), "build"]) == 0
    assert (repo / ".agtoosa/graph.db").exists()


def _spec_with_criteria(root):
    path = root / "docs/specs/spec-DEV-001-x.md"
    path.write_text("# DEV-001: X\n\n> **Status:** Build-ready\n\n## 2. Acceptance Criteria\n\n"
                    "- **AC-1**: first\n- **AC-2**: second\n\n## Tasks\n\n"
                    "- [ ] **Task 1.1**: first slice. Criteria: AC-1\n", encoding="utf-8")
    approvals.create(root, "DEV-001", "spec", path, "tester")
    (root / "tests").mkdir()
    (root / "tests/test_x.py").write_text("def test_x():  # DEV-001 AC-2\n    pass\n", encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "criteria")


def test_build_records_proof_for_each_criterion(repo):
    # DEV-422 AC-1
    from agtoosa.core import evidence
    _spec_with_criteria(repo)
    stage(repo)
    res = bl.complete_task(repo, "DEV-001", f"{GREEN} tests/test_x.py")
    assert res["proven"] == ["AC-1", "AC-2"]
    rows = [json.loads(line) for line in evidence.ledger_path(repo, "DEV-001").read_text(encoding="utf-8").splitlines()]
    assert {r["criterion"] for r in rows} == {"AC-1", "AC-2"} and all(r["exit_code"] == 0 for r in rows)


def test_a_red_build_records_no_proof(repo):
    # DEV-422 AC-1
    from agtoosa.core import evidence
    _spec_with_criteria(repo)
    stage(repo)
    with pytest.raises(bl.BuildError):
        bl.complete_task(repo, "DEV-001", RED)
    assert not evidence.ledger_path(repo, "DEV-001").exists()


def test_readiness_needs_no_extra_proof_after_build(repo):
    # DEV-422 AC-2
    from agtoosa.core import evidence
    _spec_with_criteria(repo)
    stage(repo)
    bl.complete_task(repo, "DEV-001", f"{GREEN} tests/test_x.py")
    assert evidence.status(repo, "DEV-001")["complete"] is True


def test_ship_runs_only_the_scoped_tests_locally():
    # DEV-422 AC-3
    from agtoosa.workflow import workflow_skills as ws
    ship = next(w for w in ws.WORKFLOWS if w.name == "ag-ship").body
    assert "`agtoosa test scope --base-ref origin/main --run` runs only the related tests" in ship
    assert "Run no other test command here, and do not record proof again" in ship
