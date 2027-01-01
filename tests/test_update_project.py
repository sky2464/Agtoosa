import pytest

from agtoosa.workflow import legacy_migrate as lm
from agtoosa.workflow import self_update as su, update_project as up


def project(root):
    path = root / "docs/AgToosa_Old.md"
    path.parent.mkdir()
    path.write_text("original")
    return path


def test_consent_and_breaking(tmp_path, monkeypatch):  # DEV-395 AC-3
    old = project(tmp_path)
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.0", "a.whl", "", ""))
    calls = []
    monkeypatch.setattr(up, "consent", lambda: calls.append(True) or False)
    with pytest.raises(su.UpdateError, match="accept-breaking"):
        su.run(tmp_path, "0.0.11", yes=True)
    with pytest.raises(su.UpdateError, match="conflicts"):
        su.run(tmp_path, "0.1.0", yes=True, confirm=True)
    with pytest.raises(su.UpdateError, match="cancelled"):
        su.run(tmp_path, "0.1.0", confirm=True)
    assert calls == [True] and old.exists() and not (tmp_path / ".agtoosa").exists()


def test_current_and_changed_scope(tmp_path, monkeypatch):  # DEV-395 AC-4
    old = project(tmp_path)
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.1", "a.whl", "", ""))
    assert su.run(tmp_path, "0.1.1", no_migrate=True) == 0 and old.exists()
    pending = up.preview(tmp_path, {})
    old.write_text("new scope")
    with pytest.raises(ValueError, match="changed"):
        up.apply_checked(tmp_path, pending, {})
    assert su.run(tmp_path, "0.1.1") == 0 and not old.exists()
    assert not up.preview(tmp_path, {})


def test_failed_install_never_migrates(tmp_path, monkeypatch):  # DEV-395 AC-4
    old = project(tmp_path)
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.2", "a.whl", "", ""))
    monkeypatch.setattr(su, "download", lambda *args: tmp_path / "a.whl")
    monkeypatch.setattr(su, "_installers", lambda package: [])
    with pytest.raises(su.UpdateError, match="could not be installed"):
        su.run(tmp_path, "0.1.1")
    assert old.exists()


def blocked_project(root, monkeypatch, latest="0.1.2", checksum="digest"):
    """A project whose migration cannot run, a fake release and a fake installer."""
    import subprocess
    old = project(root)
    (root / "docs/legacy").mkdir()
    (root / "docs/legacy/AgToosa_Old.md").write_text("in the way")
    calls = []
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release(latest, "a.whl", "https://x/a.whl", checksum))
    monkeypatch.setattr(su, "_installers", lambda package: [("test", ["install"])])
    monkeypatch.setattr(su.subprocess, "run", lambda argv, **kw: calls.append(argv) or subprocess.CompletedProcess(argv, 0))
    return old, calls


def test_a_blocked_project_still_gets_the_tool(tmp_path, monkeypatch, capsys):  # DEV-398 AC-4
    old, calls = blocked_project(tmp_path, monkeypatch)
    monkeypatch.setattr(su, "download", lambda *args: tmp_path / "a.whl")
    assert su.run(tmp_path, "0.1.1", folder=tmp_path / "none") == 1
    output = capsys.readouterr().out
    assert calls == [["install"]] and "updated to 0.1.2" in output and "destination collision" in output
    assert old.read_text() == "original" and not (tmp_path / ".agtoosa").exists()
    assert su.run(tmp_path, "0.1.1", folder=tmp_path / "none", no_migrate=True) == 0


def test_a_blocked_project_on_the_newest_version(tmp_path, monkeypatch, capsys):  # DEV-398 AC-4
    old, calls = blocked_project(tmp_path, monkeypatch)
    with pytest.raises(su.UpdateError, match="Nothing to install"):
        su.run(tmp_path, "0.1.2")
    assert "destination collision" in capsys.readouterr().out and not calls and old.read_text() == "original"


def test_blockers_change_no_install_rule(tmp_path, monkeypatch, capsys):  # DEV-398 AC-4
    old, calls = blocked_project(tmp_path, monkeypatch, "0.2.0", "")
    with pytest.raises(su.UpdateError, match="accept-breaking"):
        su.run(tmp_path, "0.1.1")
    with pytest.raises(su.UpdateError, match="no checksum"):
        su.run(tmp_path, "0.1.1", accept_breaking=True, folder=tmp_path / "none")
    capsys.readouterr()
    seen = []
    monkeypatch.setattr(up, "consent", lambda: seen.append(capsys.readouterr().out) or False)
    with pytest.raises(su.UpdateError, match="cancelled"):
        su.run(tmp_path, "0.1.1", accept_breaking=True, confirm=True)
    assert "destination collision" in seen[0] and not calls and old.read_text() == "original"


def test_an_unreadable_project_does_not_stop_the_tool(tmp_path, monkeypatch, capsys):  # DEV-398 AC-4
    _, calls = blocked_project(tmp_path, monkeypatch)
    monkeypatch.setattr(su, "download", lambda *args: tmp_path / "a.whl")
    monkeypatch.setattr(up.legacy_migrate, "report", lambda *a, **kw: (_ for _ in ()).throw(OSError("disk")))
    assert su.run(tmp_path, "0.1.1", folder=tmp_path / "none") == 1 and calls and "disk" in capsys.readouterr().out


def _release(monkeypatch, version):
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release(version, "a.whl", "", "digest"))


def test_no_migrate_says_not_checked_and_prints_no_count(tmp_path, capsys, monkeypatch):  # DEV-408 AC-2
    _release(monkeypatch, "0.1.4")
    (tmp_path / "Docs").mkdir()
    (tmp_path / "Docs/Master-Plan.md").write_text("plan\n", encoding="utf-8")
    assert su.run(tmp_path, "0.1.4", no_migrate=True) == 0
    out = capsys.readouterr().out
    assert "Project not checked (--no-migrate)." in out and "Pending project operations" not in out
    assert out.count("0.1.4") == 2 and "Installed: " not in out  # the version status once: the last line
    assert out.rstrip().splitlines()[-1].startswith("✅ Nothing to install")
    assert sum("✅" in line or "🚀" in line for line in out.splitlines()) == 1


def test_the_count_equals_the_listed_steps(tmp_path, capsys, monkeypatch):  # DEV-408 AC-1 AC-2
    from test_migration_report import dream
    _release(monkeypatch, "0.1.4")
    dream(tmp_path)
    assert su.run(tmp_path, "0.1.4", check=True) == 0
    lines = capsys.readouterr().out.splitlines()
    head = next(i for i, line in enumerate(lines) if line.startswith("Pending project operations: "))
    count = int(lines[head].split(": ")[1])
    steps = [line for line in lines[head + 1: head + 1 + count]]
    assert count and all(line.startswith("  ") and not line.rstrip().endswith("->") and " ->  " not in line
                         and "modify  ->" not in line for line in steps)
    assert lines[head + 1 + count] == lm.CASE_NOTE
