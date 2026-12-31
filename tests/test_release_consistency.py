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


def test_local_manifest_checks_include_nested_distribution_files(tmp_path):  # DEV-375 AC-2
    files = ("extension/package.json", ".claude-plugin/plugin.json", ".codex-plugin/plugin.json",
             "gemini-extension.json")
    for name in files:
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text('{"version": "1.2.3"}', encoding="utf-8")
    package = tmp_path / "agtoosa/__init__.py"
    package.parent.mkdir()
    package.write_text('__version__ = "1.2.2"\n', encoding="utf-8")
    found = rp.manifests(tmp_path)
    assert all(str(found[name]) == "1.2.3" for name in files)
    assert str(found["agtoosa/__init__.py"]) == "1.2.2"


def test_archives_open_tasks_and_formatted_status_agree(tmp_path):  # DEV-375 AC-3
    active = tmp_path / "docs/specs/spec-DEV-121-legacy.md"
    active.parent.mkdir(parents=True)
    active.write_text("# DEV-121: Legacy\n> **Status:** **Released**\n- [ ] unfinished\n", encoding="utf-8")
    # The recorded planning status is independent of the stricter release task gate.
    assert plan_sync.collect(tmp_path)["DEV-121"]["status"] == "done"
    assert not rp.stories(tmp_path)["DEV-121"]["done"]
    active.write_text("# DEV-121: Legacy\n> **Status:** **Released**\n- [x] done\n", encoding="utf-8")
    assert plan_sync.collect(tmp_path)["DEV-121"]["status"] == "done"
    assert rp.stories(tmp_path)["DEV-121"]["done"]
    archived = tmp_path / "docs/archive/specs" / active.name
    archived.parent.mkdir(parents=True)
    active.rename(archived)
    archived.write_text("# DEV-121: Legacy\n", encoding="utf-8")
    assert rp.stories(tmp_path)["DEV-121"]["done"]
    assert plan_sync.collect(tmp_path)["DEV-121"]["status"] == "done"
    assert plan_sync.normalize_status("✔️ **Shipped**") == "done"
    assert plan_sync.normalize_status("Not completed") != "done"


def test_table_and_spec_links_are_checked_without_erasing_history(tmp_path):  # DEV-375 AC-3
    rp.choose_rule(tmp_path, "1.0.0", ["alpha", "beta"], "minor")
    plan = tmp_path / rp.PLAN
    path = tmp_path / "docs/specs/spec-DEV-123-release.md"
    path.parent.mkdir(exist_ok=True)
    path.write_text("# DEV-123: Release\n> **Target version:** 1.0.0\n", encoding="utf-8")
    old = "| 0.9.0 | Released | 2025-01-01 | 1 of 1 stories done | DEV-004 |"
    text = plan.read_text(encoding="utf-8").replace(rp.END, old + "\n" + rp.END)
    text += ("\n| Story | Spec |\n|---|---|\n| DEV-123 | [spec](specs/wrong.md) |\n"
             "| DEV-004 | [epic](specs/epic-001-history.md) |\n")
    plan.write_text(text, encoding="utf-8")
    issues = rp.roadmap(tmp_path)["problems"]
    assert any("release table" in issue["item"] for issue in issues)
    assert any(issue["story"] == "DEV-123" and "spec link" in issue["item"] for issue in issues)
    assert plan.read_text(encoding="utf-8") == text
    plan.write_text(text.replace("wrong.md", path.name), encoding="utf-8")
    rp.refresh_table(tmp_path)
    refreshed = plan.read_text(encoding="utf-8")
    assert old in refreshed and refreshed.count("DEV-004") == 2
    assert "0 of 1 stories done | DEV-123" in refreshed
    assert not rp.record_problems(tmp_path, rp.stories(tmp_path))
    path.unlink()
    assert any("missing spec" in i["item"] for i in rp.record_problems(tmp_path, {}))
