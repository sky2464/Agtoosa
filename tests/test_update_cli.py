import pytest
from agtoosa.cli.main import main
from agtoosa.workflow import self_update as su, update_project as up


@pytest.mark.parametrize("name", ["update", "upgrade"])
def test_aliases(name, tmp_path, monkeypatch, capsys):  # DEV-395 AC-1 AC-5
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.1", "a.whl", "", ""))
    assert main([name, "--check", "--keep-legacy-ids", "--skip-case-fix", "--keep-legacy-hooks"]) == 0
    assert "latest: 0.1.1" in capsys.readouterr().out and not list(tmp_path.iterdir())
    def offline(opener):
        raise su.UpdateError("offline")
    monkeypatch.setattr(su, "newest_release", offline)
    assert main([name, "--check"]) == 1 and not list(tmp_path.iterdir())


def test_installed_handoff_and_flags(tmp_path, monkeypatch):  # DEV-395 AC-4 AC-5
    import json
    import subprocess
    from agtoosa import __version__
    major, minor, patch = su.version_numbers(__version__)
    newer = f"{major}.{minor}.{patch + 1}"
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "docs/AgToosa_Classic.md"
    path.parent.mkdir()
    path.write_text("old")
    monkeypatch.setattr(su, "newest_release", lambda _: su.Release(newer, "a.whl", "", "digest"))
    monkeypatch.setattr(su, "download", lambda *args: tmp_path / "a.whl")
    monkeypatch.setattr(su, "_installers", lambda package: [("test", ["install"])])
    calls = []
    def run(argv, **kw):
        calls.append(argv)
        if argv == ["install"]:
            return subprocess.CompletedProcess(argv, 0)
        assert argv[1:4] == ["-I", "-B", "-c"] and argv[-2] == newer
        data = json.loads(kw["input"])
        assert data["options"] == dict(keep_legacy_ids=True, skip_case_fix=True, keep_legacy_hooks=True)
        up.apply_checked(tmp_path, **data)
        return subprocess.CompletedProcess(argv, 0, stdout="done")
    monkeypatch.setattr(su.subprocess, "run", run)
    assert main(["upgrade", "--skip-case-fix", "--keep-legacy-ids", "--keep-legacy-hooks"]) == 0
    assert len(calls) == 2 and not path.exists()


def test_installed_refusal_keeps_original(tmp_path, monkeypatch):  # DEV-395 AC-4
    import subprocess
    monkeypatch.setattr(up.subprocess, "run", lambda *args, **kw:
                        subprocess.CompletedProcess(args, 1, stderr="installed version mismatch"))
    with pytest.raises(ValueError, match="version mismatch"):
        up.installed(tmp_path, "0.1.1", [], {})
    assert not list(tmp_path.iterdir())
