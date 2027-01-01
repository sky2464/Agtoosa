import subprocess
import json
from agtoosa.workflow import legacy_migrate as lm


def test_git_repair_roundtrip(tmp_path):  # DEV-394 AC-4
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=tmp_path)
    (tmp_path / "Docs/Context").mkdir(parents=True)
    (tmp_path / "Docs/Context/x.md").write_text("hello")
    readme = tmp_path / "README.md"
    readme.write_text("[x](Docs/Context/x.md)")
    git("init", "-q")
    git("add", ".")
    git("-c", "user.name=test", "-c", "user.email=test@example.org", "commit", "-qm", "fixture")
    before = git("ls-files", "-s")
    assert not lm.plan(tmp_path, skip_case_fix=True)
    mid = lm.apply(tmp_path)["id"]
    assert b"docs/context/x.md" in git("ls-files")
    assert readme.read_text() == "[x](docs/context/x.md)"
    assert not lm.apply(tmp_path)["operations"]
    lm.revert(tmp_path, mid)
    assert git("ls-files", "-s") == before and readme.read_text() == "[x](Docs/Context/x.md)"
    settings = tmp_path / ".claude/settings.json"
    settings.parent.mkdir()
    settings.write_text("{")
    assert lm.report(tmp_path)["kept"] and lm.plan(tmp_path)  # DEV-396 AC-2
    assert not lm.report(tmp_path, keep_legacy_hooks=True)["kept"]


def test_a_custom_hook_never_stops_the_other_repairs(tmp_path, monkeypatch, capsys):  # DEV-396 AC-2 AC-4
    from agtoosa.cli.main import main
    from test_hook_repair import originals, project
    hooks = originals()
    hooks["Stop"][0]["hooks"][0]["command"] += " # mine"
    settings = project(tmp_path, hooks, monkeypatch)
    before = settings.read_bytes()
    (tmp_path / "Docs/Context").mkdir(parents=True)
    (tmp_path / "Docs/Context/x.md").write_text("hello")
    for args in (["init", "-q"], ["add", "."], ["-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "x"]):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    monkeypatch.chdir(tmp_path)
    assert main(["migrate", "legacy"]) == 0
    assert "Kept as they are:\n  Stop #1: changed or custom hook" in capsys.readouterr().out
    assert main(["migrate", "--json", "legacy"]) == 0
    shown = json.loads(capsys.readouterr().out)
    assert shown["dry_run"] and shown["kept"] == lm.report(tmp_path)["kept"] and settings.read_bytes() == before
    assert main(["migrate", "legacy", "--apply"]) == 0
    assert "Stop #1" in capsys.readouterr().out
    left = json.loads(settings.read_text(encoding="utf-8"))["hooks"]
    assert left["Stop"] == hooks["Stop"] and "PostToolUse" not in left
    assert b"docs/context/x.md" in subprocess.check_output(["git", "ls-files"], cwd=tmp_path)
    mid, = lm.list_migrations(tmp_path)
    assert main(["migrate", "legacy", "--apply"]) == 0 and lm.list_migrations(tmp_path) == [mid]
    assert "nothing to do" in capsys.readouterr().out
    lm.revert(tmp_path, mid)
    assert settings.read_bytes() == before
