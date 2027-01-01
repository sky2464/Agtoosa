import subprocess

import pytest

from agtoosa.workflow import legacy_migrate as lm


def test_stale_and_failure(tmp_path, monkeypatch):  # DEV-392 AC-2
    old = tmp_path / "Docs/AgToosa_Test.md"
    old.parent.mkdir()
    old.write_bytes(b"original")
    preview = lm.plan(tmp_path)
    old.write_bytes(b"changed")
    with pytest.raises(lm.MigrateError, match="plan changed"):
        lm.apply(tmp_path, expected=preview)
    def fail(*args, **kwargs):
        raise OSError("interrupted")
    monkeypatch.setattr(lm.adapters, "install", fail)
    with pytest.raises(lm.MigrateError, match="rolled back"):
        lm.apply(tmp_path)
    assert old.read_bytes() == b"changed" and not lm.list_migrations(tmp_path)
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    with pytest.raises(lm.MigrateError, match="staged"):
        lm.plan(tmp_path)
