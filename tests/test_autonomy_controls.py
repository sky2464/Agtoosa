"""DEV-388 AC-1 and DEV-388 AC-2: offline operator controls."""

import json
import sqlite3

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import autonomy as controls


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(name, str(tmp_path))
    root = tmp_path / "checkout"
    root.mkdir()
    return root


# DEV-388 AC-1
@pytest.mark.parametrize("mode", controls.MODES)
def test_modes(repo, mode):
    assert controls.get_policy(repo)["mode"] == "observe"
    controls.set_policy(repo, mode)
    assert controls.allowed(repo, mode)
    assert controls.allowed(repo, "build") == (mode not in ("observe", "assist"))
    assert not controls.allowed(repo, "publish")
    assert not controls.allowed(repo, "unknown")


def test_scope_replaces_grants(repo):
    controls.set_policy(repo, "assist", scope="global")
    controls.set_policy(repo, "supervised")
    controls.set_policy(repo, "full-auto", scope="story", story="DEV-388", permissions=["integrate"])
    controls.set_policy(repo, "observe", scope="run", run="demo")
    assert controls.get_policy(repo.parent / "other")["mode"] == "assist"
    assert controls.get_policy(repo, story="DEV-389")["mode"] == "supervised"
    assert controls.allowed(repo, "integrate", story="DEV-388")
    assert not controls.allowed(repo, "publish", story="DEV-388")
    assert not controls.allowed(repo, "integrate", story="DEV-388", run="demo")
    with pytest.raises(ValueError):
        controls.set_policy(repo, "autonomous", permissions=["publish"])
    with pytest.raises(ValueError):
        controls.set_policy(repo, "full-auto", scope="story")


# DEV-388 AC-2
def test_checkout_never_grants_authority(repo):
    (repo / ".agtoosa").mkdir()
    (repo / ".agtoosa/autonomy.json").write_text('{"mode":"full-auto","permissions":["publish"]}')
    controls.save_checkpoint(repo, {"mode": "full-auto", "permissions": ["publish"]})
    assert not controls.allowed(repo, "publish")
    with pytest.raises(ValueError):
        controls.get_policy(repo.parent)
    with pytest.raises(ValueError):
        controls.control(repo, "stop", run="../other")


def test_controls_and_history(repo):
    controls.set_policy(repo, "full-auto", permissions=["publish"])
    data = {"story": "DEV-388", "step": 3}
    controls.save_checkpoint(repo, data)
    controls.control(repo, "pause")
    assert not controls.allowed(repo, "publish")
    assert controls.load_checkpoint(repo, run="other") is None
    with pytest.raises(ValueError):
        controls.save_checkpoint(repo, {"step": 4})
    controls.control(repo, "resume")
    assert controls.allowed(repo, "publish")
    controls.control(repo, "stop")
    with pytest.raises(ValueError):
        controls.control(repo, "resume")
    assert not controls.allowed(repo, "publish")
    assert controls.load_checkpoint(repo) == data
    assert [n["event"] for n in controls.notifications(repo)] == ["checkpoint", "pause", "resume", "stop"]


@pytest.mark.parametrize("data", [{}, [], {"bad": object()}, {"bad": float("nan")}, {"big": "x"*65536}])
def test_invalid_checkpoint(repo, data):
    with pytest.raises(ValueError):
        controls.save_checkpoint(repo, data)
    assert controls.load_checkpoint(repo) is None


def test_corrupt_record_rejected(repo):
    controls.save_checkpoint(repo, {"step": 2})
    with sqlite3.connect(repo.parent / ".agtoosa-autonomy/controls.sqlite3") as db:
        db.execute("UPDATE runs SET checkpoint='[]'")
    db.close()
    with pytest.raises(ValueError):
        controls.load_checkpoint(repo)


def test_cli(repo, capsys):
    cmd = ["-C", str(repo), "autonomy"]
    assert main(cmd + ["set", "build", "--story", "DEV-388"]) == 1
    assert main(cmd + ["set", "full-auto", "--scope", "run", "--run", "demo", "--allow", "publish"]) == 0
    assert json.loads(capsys.readouterr().out)["permissions"] == ["publish"]
    assert main(cmd + ["pause", "--run", "demo"]) == 0
    assert json.loads(capsys.readouterr().out)["status"] == "paused"
