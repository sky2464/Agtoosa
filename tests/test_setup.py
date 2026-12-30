import json
import os

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import adapters as ad
from agtoosa.workflow import global_install as gi
from agtoosa.workflow import skill_library as sl
from agtoosa.workflow import state_location as loc


# ---- DEV-209 and DEV-211 skills ----
def test_stack_detection_selects_matching_skills(tmp_path):
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"react": "18"}, "devDependencies": {"typescript": "5"}}), encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("fastapi==0.1\n", encoding="utf-8")
    (tmp_path / "Dockerfile").write_text("FROM x", encoding="utf-8")
    (tmp_path / "main.tf").write_text("", encoding="utf-8")
    assert sl.detect_stacks(tmp_path) == ["docker", "fastapi", "node", "python", "react", "terraform", "typescript"]
    assert set(sl.BASE) <= set(sl.select(tmp_path))
    empty = tmp_path / "e"
    empty.mkdir()
    assert sl.select(empty) == sorted(sl.BASE)


def test_library_is_complete_valid_and_installs_undoably(tmp_path):
    assert len(sl.LIBRARY) >= 20
    for name in sl.LIBRARY:
        text = sl.render(name)
        assert text.startswith(f"---\nname: {name}\ndescription: ") and len(text) < 2000
    written = sl.install(tmp_path, ["tdd", "react"])
    assert written == [".agtoosa/skills/tdd/SKILL.md", ".agtoosa/skills/react/SKILL.md"] and sl.installed(tmp_path) == ["react", "tdd"]
    with pytest.raises(sl.SkillError):
        sl.install(tmp_path, ["../evil"])


# ---- DEV-212 Kiro ----
def test_kiro_adapter_installs_and_keeps_user_text(tmp_path):
    assert ad.PLATFORMS["kiro"]["file"] == ".kiro/steering/agtoosa.md"
    f = tmp_path / ".kiro/steering/agtoosa.md"
    f.parent.mkdir(parents=True)
    f.write_text("# Mine\n\nKeep this.\n", encoding="utf-8")
    ad.install(tmp_path, ["kiro"], journal=False)
    assert "Keep this." in f.read_text(encoding="utf-8") and "AGTOOSA_AGENT_RULES_START" in f.read_text(encoding="utf-8")
    assert all(c["passed"] for c in (ad.check_install("kiro"), ad.check_render("kiro")))
    fresh = tmp_path / "fresh"
    fresh.mkdir()
    ad.install(fresh, ["kiro"], journal=False)
    assert (fresh / ".kiro/steering/agtoosa.md").read_text(encoding="utf-8").startswith("---\ninclusion: always\n---")


# ---- DEV-224 detection ----
def test_detects_only_installed_clis_and_installs_their_adapters(tmp_path):
    assert gi.detect(lambda n: "/bin/" + n if n in ("claude", "gemini") else None) == ["claude-code", "gemini-cli"]
    assert gi.detect(lambda n: None) == []


# ---- DEV-216 user-global ----
def test_global_install_touches_only_home_and_removes_cleanly(tmp_path):
    home, repo = tmp_path / "home", tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    (home / ".claude").mkdir()
    (home / ".claude/CLAUDE.md").write_text("# My notes\n\nKeep.\n", encoding="utf-8")
    res = gi.install(home, ["claude-code", "cursor", "codex"])
    assert res["installed"] == [".claude/CLAUDE.md", ".codex/AGENTS.md"] and res["no_global_file"] == ["cursor"]
    assert list(repo.iterdir()) == [] and gi.status(home)["claude-code"]["installed"] and not gi.status(home)["gemini-cli"]["installed"]
    first = (home / ".codex/AGENTS.md").read_bytes()
    gi.install(home, ["codex"])
    assert (home / ".codex/AGENTS.md").read_bytes() == first
    assert sorted(gi.uninstall(home)) == [".claude/CLAUDE.md", ".codex/AGENTS.md"]
    assert "Keep." in (home / ".claude/CLAUDE.md").read_text(encoding="utf-8") and "AGTOOSA" not in (home / ".claude/CLAUDE.md").read_text(encoding="utf-8")
    with pytest.raises(ad.AdapterError):
        gi.install(home, ["nope"])


# ---- DEV-222 out-of-repo ----
def test_state_moves_outside_and_back_without_loss(tmp_path):
    repo, ext = tmp_path / "repo", tmp_path / "elsewhere"
    (repo / ".agtoosa/sub").mkdir(parents=True)
    (repo / ".agtoosa/graph.db").write_text("db", encoding="utf-8")
    (repo / ".agtoosa/sub/x.json").write_text("{}", encoding="utf-8")
    target = loc.externalize(repo, ext)
    assert (repo / ".agtoosa").is_symlink() and (target / "graph.db").read_text(encoding="utf-8") == "db"
    assert (repo / ".agtoosa/sub/x.json").read_text(encoding="utf-8") == "{}"
    assert loc.status(repo)["mode"] == "external"
    with pytest.raises(loc.LocationError, match="already external"):
        loc.externalize(repo, ext)
    loc.internalize(repo)
    assert not (repo / ".agtoosa").is_symlink() and (repo / ".agtoosa/graph.db").read_text(encoding="utf-8") == "db" and loc.status(repo)["mode"] == "in-repo"
    with pytest.raises(loc.LocationError, match="outside"):
        loc.externalize(repo, repo / "inside")


# ---- CLI ----
def test_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "requirements.txt").write_text("django\n", encoding="utf-8")
    assert main(["skills", "detect"]) == 0 and main(["skills", "list"]) == 0 and main(["skills", "show", "tdd"]) == 0 and main(["skills", "show", "zzz"]) == 3
    assert main(["skills", "generate", "--dry-run"]) == 0 and main(["skills", "generate"]) == 0
    assert (tmp_path / ".agtoosa/skills/django/SKILL.md").is_file()
    home = tmp_path / "h"
    assert main(["global", "install", "claude-code", "--home", str(home)]) == 0 and main(["global", "status", "--home", str(home)]) == 0
    assert main(["global", "uninstall", "--home", str(home)]) == 0
    assert main(["state", "status"]) == 0 and main(["state", "externalize", str(tmp_path.parent / "ext-cli")]) == 0 and main(["state", "internalize"]) == 0
    assert main(["adapters", "detect"]) == 0
    capsys.readouterr()
