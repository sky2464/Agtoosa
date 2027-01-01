import pytest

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
