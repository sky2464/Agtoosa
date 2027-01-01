from agtoosa.workflow import legacy_migrate as lm


def test_repeated_mixed_tree(tmp_path):  # DEV-392 AC-1
    docs = tmp_path / "docs"
    nested = tmp_path / ".claude/worktrees/another/.claude/commands/agtoosa-plan.md"
    nested.parent.mkdir(parents=True)
    nested.write_text("different checkout")
    for name in ["legacy", "tools", "specs", "context"]:
        (docs / name).mkdir(parents=True)
    for i in range(80):
        (docs / "legacy" / str(i)).write_text("archived")
    for name in ["Master-Plan.md", "tools/agtoosa-run.sh", "specs/current.md", "notes.md"]:
        (docs / name).write_text("current")
    assert lm.plan(tmp_path) == []
    assert not lm.apply(tmp_path)["operations"]
    assert not (tmp_path / ".agtoosa").exists()
    (docs / "AgToosa_Old.md").write_text("legacy")
    assert lm.apply(tmp_path)["moved"] == 1
    before = lm.list_migrations(tmp_path)
    assert not lm.plan(tmp_path) and not lm.apply(tmp_path)["id"]
    assert lm.list_migrations(tmp_path) == before
    assert not (docs / "legacy/legacy").exists()
    (docs / "AgToosa_New.md").write_text("more")
    assert lm.plan(tmp_path)[0]["src"].endswith("New.md")


def test_cli_revert(tmp_path, capsys, monkeypatch):  # DEV-392 AC-3
    from agtoosa.cli.main import main
    monkeypatch.chdir(tmp_path)
    old = tmp_path / "docs/AgToosa_One.md"
    old.parent.mkdir()
    old.write_bytes(b"abc")
    assert main(["migrate", "legacy", "--apply"]) == 0
    mid, = lm.list_migrations(tmp_path)
    assert "revert " + mid in capsys.readouterr().out
    assert main(["migrate", "legacy", "--apply"]) == 0
    assert "revert" not in capsys.readouterr().out
    assert main(["migrate", "revert", mid]) == 0
    assert old.read_bytes() == b"abc"
