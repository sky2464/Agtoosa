"""Release evidence across local Git history, distribution surfaces and planning records."""

import json
import subprocess
import tomllib
from pathlib import Path

from agtoosa import __version__
from agtoosa.mcp.server import MCPServer
from agtoosa.workflow import plan_sync, release_plan as rp


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True,
                          text=True, encoding="utf-8").stdout


def test_first_tag_with_archived_story_not_merely_planned(tmp_path):  # DEV-375 AC-1
    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.name", "Test")
    _git(tmp_path, "config", "user.email", "test@example.org")
    rp.choose_rule(tmp_path, "0.0.8", ["alpha", "beta"], "minor")
    active = tmp_path / "docs/specs/spec-DEV-359-queue.md"
    active.parent.mkdir(exist_ok=True)
    active.write_text("# DEV-359: Queue\n> **Target version:** 0.0.8\n", encoding="utf-8")
    _git(tmp_path, "add", "docs")
    _git(tmp_path, "commit", "-qm", "plan")
    _git(tmp_path, "tag", "v0.0.6")
    assert not rp.early_deliveries(tmp_path, rp.stories(tmp_path))
    archive = tmp_path / "docs/archive/specs"
    archive.mkdir(parents=True, exist_ok=True)
    active.rename(archive / active.name)
    _git(tmp_path, "add", "docs")
    _git(tmp_path, "commit", "-qm", "deliver")
    _git(tmp_path, "tag", "-a", "v0.0.7", "-m", "published")
    _git(tmp_path, "tag", "v0.0.8")
    before = _git(tmp_path, "show-ref", "--tags")
    issues = [p for p in rp.roadmap(tmp_path)["problems"] if p.get("tag")]
    assert [(i["story"], i["tag"], i["target"]) for i in issues] == [("DEV-359", "v0.0.7", "0.0.8")]
    assert _git(tmp_path, "show-ref", "--tags") == before
    assert not _git(tmp_path, "status", "--porcelain", "--", "docs")


def test_release_surfaces_agree():  # DEV-375 AC-2
    root = Path(__file__).resolve().parents[1]
    package = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    extension = json.loads((root / "extension/package.json").read_text(encoding="utf-8"))
    init = MCPServer(root).handle_message({"id": 1, "method": "initialize", "params": {}})
    assert package["project"]["version"] == extension["version"] == __version__
    assert init["result"]["serverInfo"]["version"] == __version__


def test_historical_id_and_delivered_status_survive_collection(tmp_path):  # DEV-375 AC-3
    plan = tmp_path / rp.PLAN
    plan.parent.mkdir()
    plan.write_text("| Story | Title | Status |\n|---|---|---|\n"
                    "| DEV-004 | Historic | Delivered 2025-02-01 |\n", encoding="utf-8")
    assert plan_sync.collect(tmp_path)["DEV-004"]["status"] == "done"
