import subprocess
import pytest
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
    with pytest.raises(lm.MigrateError):
        lm.plan(tmp_path)
    assert lm.plan(tmp_path, keep_legacy_hooks=True)
