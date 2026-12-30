"""Tests for the local session handoff behind /ag-handoff."""

import json
import subprocess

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
