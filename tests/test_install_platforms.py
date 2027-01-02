"""DEV-323 Task 4.1: eight more assistants, per-user and --project installs."""

import sys
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.cli.main import main
from agtoosa.core import agent_rules as ar
from agtoosa.workflow import adapters as ad
from agtoosa.workflow import global_install as gi

NEW = ["cline", "roo-code", "aider", "continue", "zed", "amp", "trae", "codebuddy"]


def _tree(root):
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_ac1_seventeen_platforms_and_defaults_unchanged():
    """DEV-323 AC-1"""
    assert set(NEW) <= set(ad.PLATFORMS) and len(ad.PLATFORMS) >= 16
    assert not set(NEW) & set(ad.DEFAULT_PLATFORMS)


@pytest.mark.parametrize("pid", NEW)
def test_ac1_project_install_idempotent_and_uninstall(tmp_path, pid):
    """DEV-323 AC-1"""
    assert ad.check_install(pid)["passed"] and ad.check_render(pid)["passed"]
    ad.install(tmp_path, [pid], journal=False)
    first = _tree(tmp_path)
    ad.install(tmp_path, [pid], journal=False)
    assert _tree(tmp_path) == first
    target = tmp_path / ad.PLATFORMS[pid]["file"]
    assert ar.RULES_START_TAG in target.read_text(encoding="utf-8")
    assert ad.uninstall(tmp_path, [pid]) == [ad.PLATFORMS[pid]["file"]]
    assert not target.exists() or ar.RULES_START_TAG not in target.read_text(encoding="utf-8")


def test_ac1_uninstall_keeps_user_text(tmp_path):
    """DEV-323 AC-1"""
    f = tmp_path / "CONVENTIONS.md"
    f.write_text("# Mine\n\nKeep this line.\n", encoding="utf-8")
    ad.install(tmp_path, ["aider"], journal=False)
    ad.uninstall(tmp_path, ["aider"])
    assert "Keep this line." in f.read_text(encoding="utf-8") and ar.RULES_START_TAG not in f.read_text(encoding="utf-8")


def test_ac1_cli_user_install_twice_then_uninstall(tmp_path, capsys, monkeypatch):
    # The uninstall backup goes under the user's home; on Windows the temporary folders live there too, so a
    # real `~/.agtoosa` makes every later test look as if it sat inside one project.
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "user")
    """DEV-323 AC-1"""
    home = tmp_path / "home"
    args = ["install", "--home", str(home)] + sum((["--platform", p] for p in NEW), [])
    assert main(args) == 0
    snap = _tree(home)
    assert main(args) == 0 and _tree(home) == snap
    out = capsys.readouterr().out
    assert "aider" in out and "--project" in out  # truthful: no user-level file
    for pid in ("cline", "roo-code", "continue", "amp", "codebuddy"):
        assert ar.RULES_START_TAG in (home / gi.GLOBAL_FILES[pid]).read_text(encoding="utf-8")
    (home / "notes.md").write_text("mine", encoding="utf-8")
    (tmp_path / "proj").mkdir()
    assert main(["-C", str(tmp_path / "proj"), "uninstall", "--global", "--home", str(home), "--yes"]) == 0  # DEV-407: wider scope is explicit
    assert (home / "notes.md").read_text(encoding="utf-8") == "mine"
    for pid in ("cline", "amp"):
        assert ar.RULES_START_TAG not in (home / gi.GLOBAL_FILES[pid]).read_text(encoding="utf-8")


def test_ac2_project_install_prints_git_add_hint(tmp_path, capsys, monkeypatch):
    """DEV-323 AC-2"""
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".git").mkdir()
    rc = main(["install", "--project", "--platform", "cline", "--platform", "zed"])
    out = capsys.readouterr().out
    assert rc == 0
    assert "git add .clinerules/agtoosa.md .rules" in out
    assert (tmp_path / ".rules").is_file()


def test_unknown_platform_fails(tmp_path):
    assert main(["install", "--project", "--platform", "nope"]) == 3
