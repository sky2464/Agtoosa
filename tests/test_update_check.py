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
