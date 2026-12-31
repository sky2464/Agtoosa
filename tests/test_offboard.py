"""One command takes a whole setup back out, and setup asks before blocking hooks (DEV-344)."""

import json
import os
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli import offboard_cmd
from agtoosa.cli.main import main
from agtoosa.core import agent_rules as ar
from agtoosa.watcher import hooks
from agtoosa.workflow import hook_guard
from agtoosa.workflow import offboard as ob
from agtoosa.workflow import state_location


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "home")
    root = tmp_path / "shop"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "app.py").write_text("def hello():\n    return 1\n", encoding="utf-8")
    return root


def files(root):
    """Every file outside .git, plus the git hooks that are not samples."""
    out = {}
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if rel.parts[0] == ".git" and (rel.parts[1:2] != ("hooks",) or path.suffix == ".sample"):
            continue
        out[rel.as_posix()] = path.read_bytes() if path.is_file() else None
    return out


def cli(capsys, root, *argv):
    capsys.readouterr()
    code = main(["-C", str(root), *argv])
    return code, capsys.readouterr().out


def terminal(monkeypatch, answer):
    asked = []
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)
    monkeypatch.setattr("builtins.input", lambda q: asked.append(q) or answer(q))
    return asked


def mine(root, newline="\n"):
    """A project that already has its own files in every place setup writes to."""
    texts = {
        "CLAUDE.md": "# Mine\n\nKeep this.\n",
        ".mcp.json": json.dumps({"mcpServers": {"other": {"command": "other"}}}, indent=2) + "\n",
        ".claude/settings.json": json.dumps({"model": "x", "hooks": {"PreToolUse": [
            {"matcher": "Bash", "hooks": [{"type": "command", "command": "echo mine"}]}]}}, indent=2) + "\n",
        ".claude/skills/ag-plan/SKILL.md": "my own skill\n",
        ".cursor/commands/deploy.md": "my own command\n",
        "docs/context/product.md": "# My product\n",
        ".git/hooks/pre-commit": "#!/bin/sh\necho mine\n",
    }
    for rel, text in texts.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text, encoding="utf-8", newline=newline)


@pytest.mark.parametrize("prepared", [None, "\n", "\r\n"])
@pytest.mark.parametrize("flags", [("--git-hooks", "--goal", "Sell shoes", "--first-version", "0.1.0"), ("--no-graph",)])
def test_offboard_puts_the_project_back(repo, capsys, prepared, flags):  # DEV-344 AC-1 AC-3 AC-4, DEV-325 AC-4
    if prepared:
        mine(repo, newline=prepared)
    before = files(repo)
    assert cli(capsys, repo, "onboard", *flags)[0] == 0
    assert cli(capsys, repo, "adapters", "install")[0] == 0
    after_setup = files(repo)
    assert after_setup != before
    code, out = cli(capsys, repo, "offboard", "--yes", "--json")
    done = json.loads(out)
    assert code == 0 and done["removed"] and files(repo) == before
    # the backup holds what was there, and copying it over the project restores the setup
    subprocess.run(["cp", "-R", done["files"] + "/.", str(repo)], check=True)
    assert {k: v for k, v in files(repo).items() if v is not None} == {k: v for k, v in after_setup.items() if v is not None}
    assert Path(done["backup"]).is_relative_to(repo.parent / "home" / ".agtoosa" / "removed")
    assert json.loads((Path(done["backup"]) / "manifest.json").read_text(encoding="utf-8"))["project"] == str(repo)


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"], ids=["lf", "crlf"])
def test_offboard_preserves_user_bytes_and_backs_up_installed_bytes(repo, capsys, ending):
    # DEV-351 AC-2
    rules = repo / "CLAUDE.md"
    original = ending.join([b"# Project", b"", "Keep café and 東京.".encode("utf-8"), b""])
    rules.write_bytes(original)
    assert cli(capsys, repo, "onboard", "--no-graph", "--no-git-hooks")[0] == 0
    installed = rules.read_bytes()
    assert installed != original
    code, output = cli(capsys, repo, "offboard", "--yes", "--json")
    assert code == 0
    backup = Path(json.loads(output)["files"]) / rules.name
    assert backup.read_bytes() == installed
    assert rules.read_bytes() == original


def test_listing_changes_nothing_without_a_yes(repo, capsys, monkeypatch):  # DEV-344 AC-1 AC-2
    cli(capsys, repo, "onboard", "--git-hooks")
    before = files(repo)
    code, out = cli(capsys, repo, "offboard")
    assert code == 0 and "Nothing was changed" in out and "agtoosa offboard --yes" in out
    for shown in ("Git hooks", "pre-push", "CLAUDE.md", ".mcp.json", ".claude/settings.json", "ag-plan", ".agtoosa", "docs/Master-Plan.md"):
        assert shown in out, shown
    assert json.loads(cli(capsys, repo, "offboard", "--json")[1])["removed"] is False
    assert "Nothing was changed" in cli(capsys, repo, "offboard", "--yes", "--dry-run")[1]
    asked = terminal(monkeypatch, lambda q: "")
    args = type("A", (), {"yes": False, "dry_run": False, "json": False, "backup_dir": None})
    assert offboard_cmd.cmd_offboard(args, repo) == 0
    assert len(asked) == 1 and files(repo) == before
    terminal(monkeypatch, lambda q: "y")
    assert offboard_cmd.cmd_offboard(args, repo) == 0
    assert not (repo / ".agtoosa").exists()


def test_a_project_without_a_setup(repo, capsys):  # DEV-344 AC-1
    (repo / "docs").mkdir()
    (repo / "docs/Master-Plan.md").write_text("# My plan\n", encoding="utf-8")
    before = files(repo)
    code, out = cli(capsys, repo, "offboard", "--yes")
    assert code == 0 and "No Agtoosa setup found" in out and files(repo) == before


def test_your_writing_stays(repo, capsys):  # DEV-344 AC-3
    cli(capsys, repo, "onboard", "--goal", "Sell shoes")
    (repo / "docs/context/product.md").write_text("# Product\n\nWritten by me.\n", encoding="utf-8")
    (repo / "docs/specs/spec-DEV-001-x.md").write_text("# DEV-001: X\n", encoding="utf-8")
    (repo / "AGENTS.md").write_text((repo / "AGENTS.md").read_text(encoding="utf-8") + "\n## Mine\n\nAdded later.\n", encoding="utf-8")
    cli(capsys, repo, "onboard")  # a second run must not claim the edited file
    data = json.loads(cli(capsys, repo, "offboard", "--yes", "--json")[1])
    assert "Written by me." in (repo / "docs/context/product.md").read_text(encoding="utf-8")
    assert (repo / "docs/specs/spec-DEV-001-x.md").exists() and not (repo / "docs/context/workflow.md").exists()
    agents = (repo / "AGENTS.md").read_text(encoding="utf-8")
    assert agents.endswith("\n## Mine\n\nAdded later.\n") and ar.RULES_START_TAG not in agents
    assert {"docs/context/product.md", "docs/specs"} <= {k["path"] for k in data["kept"]}


def test_a_setup_made_before_the_record_existed(repo, capsys):  # DEV-344 AC-3
    before = files(repo)
    cli(capsys, repo, "onboard")
    (repo / ob.RECORD).unlink()
    cli(capsys, repo, "offboard", "--yes")
    assert files(repo) == before


def test_what_cannot_be_read_safely_is_left_and_named(repo, capsys):  # DEV-344 AC-3
    cli(capsys, repo, "onboard", "--no-graph")
    (repo / ".mcp.json").write_text('{"mcpServers": {"agtoosa": ', encoding="utf-8")
    (repo / "AGENTS.md").write_text("# Mine\n" + ar.RULES_START_TAG + "\ncut off\n", encoding="utf-8")
    data = json.loads(cli(capsys, repo, "offboard", "--yes", "--json")[1])
    assert {".mcp.json", "AGENTS.md"} <= {k["path"] for k in data["kept"]}
    assert "cut off" in (repo / "AGENTS.md").read_text(encoding="utf-8") and (repo / ".mcp.json").exists()


def test_links_are_followed_only_inside_the_project(repo, tmp_path, capsys):  # DEV-344 AC-3
    outside = tmp_path / "shared.md"
    outside.write_text(ar.AGENT_INSTRUCTIONS_BODY + "\n", encoding="utf-8")
    (repo / "GEMINI.md").symlink_to(outside)
    (repo / "AGENTS.md").write_text("# Mine\n", encoding="utf-8")
    (repo / "CLAUDE.md").symlink_to("AGENTS.md")
    cli(capsys, repo, "onboard", "--no-graph", "-t", "claude")
    state_location.externalize(repo, tmp_path / "states")
    target = Path(os.readlink(repo / ".agtoosa"))
    data = json.loads(cli(capsys, repo, "offboard", "--yes", "--json")[1])
    assert outside.read_text(encoding="utf-8") == ar.AGENT_INSTRUCTIONS_BODY + "\n"
    assert (repo / "AGENTS.md").read_text(encoding="utf-8") == "# Mine\n" and (repo / "CLAUDE.md").is_symlink()
    assert not (repo / ".agtoosa").is_symlink() and target.is_dir()
    assert {"GEMINI.md", str(target)} <= {k["path"] for k in data["kept"]}


def test_nothing_is_removed_without_a_good_backup(repo, tmp_path, capsys):  # DEV-344 AC-4
    cli(capsys, repo, "onboard", "--no-graph")
    before = files(repo)
    assert cli(capsys, repo, "offboard", "--yes", "--backup-dir", str(repo / "bak"))[0] == 1
    blocker = tmp_path / "a-file"
    blocker.write_text("x", encoding="utf-8")
    code, out = cli(capsys, repo, "offboard", "--yes", "--json", "--backup-dir", str(blocker))
    assert code == 1 and "nothing was removed" in json.loads(out)["error"] and files(repo) == before
    shown = ob.survey(repo)
    (repo / "CLAUDE.md").write_text("changed meanwhile\n", encoding="utf-8")
    with pytest.raises(ob.OffboardError, match="changed after"):
        ob.remove(repo, shown)


def test_an_interrupted_run_can_be_finished(repo, capsys, monkeypatch):  # DEV-344 AC-4
    before = files(repo)
    cli(capsys, repo, "onboard")
    with monkeypatch.context() as patch:
        def fail(*a):
            raise OSError("busy")
        patch.setattr(ob.shutil, "move", fail)
        with pytest.raises(ob.OffboardError, match="The backup is in"):
            ob.remove(repo, ob.survey(repo))
    assert cli(capsys, repo, "offboard", "--yes")[0] == 0 and files(repo) == before


def test_an_agent_can_list_but_not_remove(repo):  # DEV-344 AC-5
    def allowed(command):
        return hook_guard.evaluate({"tool_name": "Bash", "tool_input": {"command": command}}, repo).allow
    assert allowed("agtoosa offboard") and allowed("agtoosa offboard --json") and allowed("agtoosa offboard; echo --yes")
    for command in ("agtoosa offboard --yes", "agtoosa offboard -y", "agtoosa -C . offboard --json --yes", "cd x && agtoosa offboard --ye"):
        assert not allowed(command), command


@pytest.mark.parametrize("command", ["onboard", "setup"])
def test_blocking_hooks_need_a_yes(repo, capsys, command):  # DEV-344 AC-6
    code, out = cli(capsys, repo, command)
    here = hooks.get_git_hooks_status(repo)
    assert code == 0 and not here["pre-commit"] and not here["pre-push"] and here["post-merge"]
    assert "agtoosa guard --install-hooks" in out
    cli(capsys, repo, command, "--git-hooks")
    assert all(hooks.get_git_hooks_status(repo).values())
    out = cli(capsys, repo, command)[1]  # already agreed to: kept, refreshed and not asked again
    assert all(hooks.get_git_hooks_status(repo).values()) and hooks.new_blocking_hooks(repo) == []


@pytest.mark.parametrize("answer,added", [("y", True), ("", False), ("no", False)])
def test_onboarding_asks_at_a_terminal(repo, monkeypatch, answer, added):  # DEV-344 AC-6
    asked = terminal(monkeypatch, lambda q: answer if "git hooks" in q else "skip")
    assert main(["-C", str(repo), "onboard", "--no-graph"]) == 0
    question = next(q for q in asked if "git hooks" in q)
    assert "pre-commit can block a commit and pre-push can block a push" in question
    assert hooks.get_git_hooks_status(repo)["pre-commit"] is added


def test_no_git_hooks_still_means_none(repo, capsys, monkeypatch):  # DEV-344 AC-6
    asked = terminal(monkeypatch, lambda q: "skip")
    assert main(["-C", str(repo), "onboard", "--no-graph", "--no-git-hooks"]) == 0
    assert not any("git hooks" in q for q in asked) and not any(hooks.get_git_hooks_status(repo).values())
