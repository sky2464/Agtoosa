"""`agtoosa uninstall`: the project by default, the home folder and the tool only when asked (DEV-407)."""

import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import global_install as gi
from agtoosa.workflow import other_copies as oc
from agtoosa.workflow import uninstall as un

UV = Path("/Users/me/.local/share/uv/tools/agtoosa/bin/agtoosa")


@pytest.fixture
def setup(tmp_path, monkeypatch, capsys):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setattr(Path, "home", lambda: home)
    root = tmp_path / "shop"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    (root / "app.py").write_text("x = 1\n", encoding="utf-8")
    assert main(["-C", str(root), "adapters", "install"]) == 0
    (home / ".claude").mkdir()
    (home / ".claude/CLAUDE.md").write_text("# Mine\n\nKeep.\n", encoding="utf-8")
    gi.install(home, ["claude-code", "codex"])
    capsys.readouterr()
    return root, home


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def never(*a, **k):
    raise AssertionError("the tool must not be removed")


def test_default_touches_only_the_project(setup):  # DEV-407 AC-1
    root, home = setup
    home_before = snapshot(home)
    shown = un.plan(root, home)
    assert shown.project.items and not shown.global_files and shown.tool is None
    done = un.run(shown, runner=never)
    assert done["project"] and done["global"] is None and done["tool"] is None
    assert not (root / ".agtoosa").exists() or not un.plan(root, home).project.items
    after = {k: v for k, v in snapshot(home).items() if not k.startswith(".agtoosa/removed/")}
    assert after == home_before


def test_global_backs_up_then_removes_only_our_block(setup):  # DEV-407 AC-2
    root, home = setup
    shown = un.plan(root, home, un.scope_of(global_=True))
    assert shown.global_files == [".claude/CLAUDE.md", ".codex/AGENTS.md"]
    before = (home / ".claude/CLAUDE.md").read_bytes()
    done = un.run(shown, backup_base=home / "bk", runner=never)
    assert gi.managed_files(home) == []
    assert "Keep." in (home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
    assert (Path(done["global"]["backup"]) / "files/.claude/CLAUDE.md").read_bytes() == before


def test_global_reads_only_while_planning(setup):  # DEV-407 AC-2
    root, home = setup
    before = snapshot(home)
    un.plan(root, home, un.scope_of(all_=True), command=UV, windows=False)
    assert snapshot(home) == before


@pytest.mark.parametrize("path,command,runs", [
    (UV, "uv tool uninstall agtoosa", True),
    (Path("/Users/me/.local/pipx/venvs/agtoosa/bin/agtoosa"), "pipx uninstall agtoosa", True),
    (Path("/opt/homebrew/Cellar/agtoosa/0.1.5/bin/agtoosa"), "brew uninstall agtoosa", True),
    (Path("/usr/local/bin/agtoosa"), f'rm "{Path("/usr/local/bin/agtoosa")}"', False),  # the system's own separators
])
def test_tool_runs_only_known_package_managers(setup, path, command, runs):  # DEV-407 AC-3
    root, home = setup
    shown = un.plan(root, home, un.scope_of(tool=True), command=path, windows=False)
    assert (shown.tool, shown.tool_runs) == (command, runs)
    ran = []
    done = un.run(shown, runner=lambda argv, **k: ran.append(argv) or SimpleNamespace(returncode=0, stderr=""))
    assert done["tool"] == {"command": command, "ran": runs}
    assert ran == ([command.split()] if runs else [])


def test_tool_is_never_run_on_windows():  # DEV-407 AC-3
    assert not oc.runnable("uv tool uninstall agtoosa", windows=True)
    assert oc.runnable("uv tool uninstall agtoosa", windows=False)


def test_tool_runs_last_and_a_failure_says_the_rest_finished(setup):  # DEV-407 AC-3
    root, home = setup
    order = []
    shown = un.plan(root, home, un.scope_of(all_=True), command=UV, windows=False)

    def runner(argv, **k):
        order.append((bool(gi.managed_files(home)), bool(un.plan(root, home).project.items)))
        return SimpleNamespace(returncode=2, stderr="locked")
    with pytest.raises(un.UninstallError, match="already finished"):
        un.run(shown, backup_base=home / "bk", runner=runner)
    assert order == [(False, False)]


def test_all_equals_global_and_tool_in_any_order():  # DEV-407 AC-4
    assert un.scope_of(all_=True) == un.scope_of(global_=True, tool=True) == un.scope_of(tool=True, global_=True)
    assert un.scope_of() == frozenset()


def test_a_change_after_the_preview_removes_nothing(setup):  # DEV-407 AC-1 AC-2
    root, home = setup
    shown = un.plan(root, home, un.scope_of(global_=True))
    gi.uninstall(home)
    before = snapshot(root)
    with pytest.raises(un.UninstallError, match="nothing was removed"):
        un.run(shown, runner=never)
    assert snapshot(root) == before


# ---- the command ---------------------------------------------------------------------------------
import json  # noqa: E402

from agtoosa.cli import setup_cmds  # noqa: E402


def cli(capsys, root, *argv):
    capsys.readouterr()
    code = main(["-C", str(root), "uninstall", *argv])
    return code, capsys.readouterr().out


def test_cli_default_matches_offboard(setup, capsys, tmp_path):  # DEV-407 AC-1
    root, home = setup
    code, listed = cli(capsys, root, "--dry-run")
    capsys.readouterr()
    main(["-C", str(root), "offboard", "--dry-run"])
    offboard = capsys.readouterr().out
    body = [line for line in offboard.splitlines()[1:] if line.strip() and not line.startswith("Nothing was changed")]
    assert code == 0 and all(line in listed for line in body)
    assert "Home folder" not in listed and "tool itself" not in listed
    home_before = gi.managed_files(home)
    code, out = cli(capsys, root, "--yes", "--backup-dir", str(tmp_path / "bk"))
    assert code == 0 and "Project backup" in out and gi.managed_files(home) == home_before


def test_cli_dry_run_and_no_terminal_change_nothing(setup, capsys):  # DEV-407 AC-5
    root, home = setup
    before_root, before_home = snapshot(root), snapshot(home)
    code, out = cli(capsys, root, "--all", "--dry-run")
    assert code == 0 and "Home folder" in out and "tool itself" in out and "This project" in out
    code, out = cli(capsys, root, "--all")  # pytest gives no terminal
    assert code == 0 and "agtoosa uninstall --yes --global --tool" in out
    assert snapshot(root) == before_root and snapshot(home) == before_home


def test_cli_one_preview_lists_every_step_in_order(setup, capsys):  # DEV-407 AC-5
    root, _ = setup
    out = cli(capsys, root, "--all", "--dry-run")[1]
    assert out.index("This project") < out.index("Home folder") < out.index("tool itself")


def test_cli_project_flag_is_accepted_and_json_reports_each_step(setup, capsys, tmp_path, monkeypatch):  # DEV-407 AC-6
    root, home = setup
    code, out = cli(capsys, root, "--project", "--dry-run")
    assert code == 0 and "--project is the default now" in out
    monkeypatch.setattr(oc, "running_command", lambda argv0=None: UV)
    monkeypatch.setattr(oc, "runnable", lambda command, windows=None: False)
    code, out = cli(capsys, root, "--all", "--json", "--yes", "--backup-dir", str(tmp_path / "bk"))
    data = json.loads(out)
    assert code == 0 and data["removed"] and data["result"]["project"] and data["result"]["global"]
    assert data["result"]["tool"] == {"command": "uv tool uninstall agtoosa", "ran": False}
    assert data["global"]["files"] == [".claude/CLAUDE.md", ".codex/AGENTS.md"]


def test_cli_failure_exits_non_zero(setup, capsys, monkeypatch):  # DEV-407 AC-3 AC-5
    root, _ = setup
    monkeypatch.setattr(setup_cmds, "sys", setup_cmds.sys)

    def boom(*a, **k):
        raise un.UninstallError("stopped")
    monkeypatch.setattr(un, "run", boom)
    code, _ = cli(capsys, root, "--yes")
    assert code == 1


def test_help_and_readme_describe_the_default_and_flags(capsys):  # DEV-407 AC-7
    with pytest.raises(SystemExit):
        main(["uninstall", "--help"])
    out = capsys.readouterr().out
    assert "current project only" in " ".join(out.split())
    assert all(flag in out for flag in ("--global", "--tool", "--all"))
    readme = (Path(__file__).resolve().parent.parent / "README.md").read_text(encoding="utf-8")
    assert all(cmd in readme for cmd in ("agtoosa uninstall --global", "agtoosa uninstall --tool", "agtoosa uninstall --all"))
