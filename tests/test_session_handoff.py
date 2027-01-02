"""Tests for the local session handoff behind /ag-handoff."""

import json
import subprocess
from pathlib import Path

import pytest

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import session_handoff as sh

SPEC = """# DEV-001: Sample story

> **Status:** Build-ready

## 1. Goal Contract

- Outcome: a fresh AI session can resume from local files.
- Success proof: tests pass.

## 2. Acceptance Criteria

- **AC-1**: The handoff names the active story.

## 3. Tasks

- [ ] **Task 1.1**: Write the handoff
- [ ] **Task 1.2**: Read it next session
"""


def git(root, *args):
    subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)


def repo(tmp_path):
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/spec-DEV-001-sample-story.md").write_text(SPEC, encoding="utf-8")
    (tmp_path / "docs/Master-Plan.md").write_text("# Master Plan\n", encoding="utf-8")
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "T")
    (tmp_path / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    return tmp_path


def test_session_handoff_captures_plan_git_and_redacted_notes(tmp_path):
    root = repo(tmp_path)
    res = sh.write(root, notes=["decided to keep handoff in docs", "token ghp_" + "a" * 36])
    assert res["path"] == "docs/handoffs/SESSION.md"
    assert res["story"] == "DEV-001"
    assert res["phase"] == "build"
    target = root / res["path"]
    text = target.read_text(encoding="utf-8")
    assert text.startswith("# Session Handoff\n")
    assert "DEV-001 — Sample story" in text
    assert "Phase:** build" in text
    assert "decided to keep handoff in docs" in text
    assert "ghp_" not in text
    assert "init" in text
    assert "Task 1.1" in text


def test_cli_handoff_session_json_and_missing_story(tmp_path, capsys):
    root = repo(tmp_path)
    assert main(["-C", str(root), "handoff", "--session", "--note", "next run pytest", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["path"] == "docs/handoffs/SESSION.md"
    text = (root / "docs/handoffs/SESSION.md").read_text(encoding="utf-8")
    assert "next run pytest" in text
    assert "agtoosa" in text
    assert main(["-C", str(root), "handoff"]) == 3
    capsys.readouterr()
    assert main(["-C", str(root), "handoff", "--session"]) == 0
    capsys.readouterr()
    assert (root / "docs/handoffs/SESSION.md").read_text(encoding="utf-8").count("# Session Handoff") == 1


def _checkpoint_repo(tmp_path):
    import subprocess
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.email=a@b.c", "-c", "user.name=a", "commit", "-qm", "base"], cwd=tmp_path, check=True)
    return tmp_path


def test_a_second_process_reads_the_last_complete_checkpoint(tmp_path, monkeypatch):
    # DEV-416 AC-1
    import os
    import subprocess
    import sys

    from agtoosa.workflow import request_checkpoint as cp

    (tmp_path / "one").mkdir()
    root = _checkpoint_repo(tmp_path / "one")
    cp.save(root, "verify", task="DEV-1 Task 1.1")

    def dies(*_args):
        raise KeyboardInterrupt

    monkeypatch.setattr(cp.os, "replace", dies)
    with pytest.raises(KeyboardInterrupt):
        cp.save(root, "reconcile", task="DEV-1 Task 2.1")
    monkeypatch.undo()
    assert cp.load(root)[0]["next"] == "verify"
    code = "from pathlib import Path; import sys; from agtoosa.workflow import request_checkpoint as c; print(c.load(Path(sys.argv[1]))[0]['task'])"
    repo = Path(__file__).resolve().parents[1]
    done = subprocess.run([sys.executable, "-c", code, str(root)], cwd=repo, capture_output=True, text=True, check=True)
    assert done.stdout.strip() == "DEV-1 Task 1.1"
    other = tmp_path / "two"
    (other / ".agtoosa").mkdir(parents=True)
    (other / cp.PATH).write_text((root / cp.PATH).read_text(encoding="utf-8"), encoding="utf-8")
    assert cp.load(other) == (None, "the checkpoint belongs to another folder")
    for bad in ("{", '{"task": "DEV-1"}', "[]"):
        (root / cp.PATH).write_text(bad, encoding="utf-8")
        assert cp.load(root) == (None, "the checkpoint is damaged")


def test_a_checkpoint_keeps_only_safe_local_fields(tmp_path):
    # DEV-416 AC-2
    from agtoosa.workflow import request_checkpoint as cp

    root = _checkpoint_repo(tmp_path)
    for bad in ({"evidence": ["../outside"]}, {"evidence": ["/etc/passwd"]}, {"task": "rm -rf /"},
                {"operations": [("tag", "ghp_abcdefghijklmnopqrstuvwxyz0123456789", "done")]}):
        with pytest.raises(cp.CheckpointError):
            cp.save(root, "edit", **bad)
    with pytest.raises(cp.CheckpointError):
        cp.save(root, "rm -rf")
    record = cp.save(root, "edit", evidence=["reports/junit.xml"])
    assert set(record) == {"schema", "worktree", "branch", "commit", "inputs", "task", "next", "evidence", "operations", "at"}
    assert "request-checkpoint" not in cp._git(root, "status", "--porcelain", "--untracked-files=all")
