import pytest
from agtoosa.workflow import self_update as su


def test_read_only_source(tmp_path, capsys, monkeypatch):  # DEV-395 AC-1
    path = tmp_path / "pyproject.toml"
    path.write_text('name = "agtoosa"')
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.0", "a.whl", "", ""))
    monkeypatch.setattr(su.subprocess, "run", lambda *a, **kw: pytest.fail("installer or pull"))
    assert su.run(tmp_path, "0.0.11", check=True) == 0
    output = capsys.readouterr().out
    assert "0.0.11" in output and "0.1.0" in output and "--accept-breaking" in output
    assert list(tmp_path.iterdir()) == [path]


def test_check_exit_code_follows_the_blockers(tmp_path, capsys, monkeypatch):  # DEV-398 AC-1 AC-2
    from test_migration_report import commit, git, tree, write
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.2", "a.whl", "", "digest"))
    write(tmp_path, "Docs/Master-Plan.md", "plan\n")
    write(tmp_path, "Docs/Context/start.md", "hello\n")
    write(tmp_path, "repos.yml", "plan: Docs/Master-Plan.md\n")
    write(tmp_path, ".codex/hooks.json", '{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo AgToosa"}]}]}}')
    commit(tmp_path)
    before = tree(tmp_path), git(tmp_path, "ls-files", "-s")
    assert su.run(tmp_path, "0.1.1", check=True) == 0
    output = capsys.readouterr().out
    assert "repos.yml:1 Docs/Master-Plan.md" in output and ".codex/hooks.json" in output
    write(tmp_path, "README.md", "[gone](Docs/Context/gone.md) [also](Docs/Context/also.md)\n")
    commit(tmp_path)
    assert su.run(tmp_path, "0.1.1", check=True) == 1
    output = capsys.readouterr().out
    assert "gone.md" in output and "also.md" in output
    (tmp_path / "README.md").unlink()
    git(tmp_path, "rm", "-q", "--cached", "README.md")
    assert (tree(tmp_path), git(tmp_path, "ls-files", "-s")) == before and not (tmp_path / ".agtoosa").exists()
