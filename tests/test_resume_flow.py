"""Another session continues safely, or says why it cannot (DEV-416)."""

import subprocess

import pytest

from agtoosa.workflow import request_checkpoint as cp
from agtoosa.workflow import request_flow as rf


def git(root, *args):
    subprocess.run(["git", "-c", "user.email=a@b.c", "-c", "user.name=a", *args], cwd=root, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    (tmp_path / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    (tmp_path / "test_a.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def test_status_reads_and_continue_takes_the_next_step(repo):
    # DEV-416 AC-3
    cp.save(repo, "reconcile", task="DEV-1 Task 1.1")
    before = (repo / cp.PATH).read_bytes()
    assert rf.resume(repo, "what's left?").action == "answer" and (repo / cp.PATH).read_bytes() == before
    assert rf.resume(repo).action == "reconcile"
    (repo / "test_a.py").write_text("def test_a():\n    assert True\n", encoding="utf-8")
    assert rf.resume(repo).action == "verify"


def test_another_branch_or_an_unknown_outcome_blocks_replay(repo):
    # DEV-416 AC-4
    record = cp.save(repo, "ship", operations=[("tag", "v1.0.0", "unknown"), ("idea", "dark-mode", "done")])
    assert rf.resume(repo).needs == "remote state"
    assert cp.recorded(record, "idea", "dark-mode") and not cp.recorded(record, "tag", "v1.0.0")
    cp.save(repo, "ship")
    assert rf.resume(repo).action == "authorize"
    assert rf.resume(repo, authorized=["publish"]).action == "plan"
    git(repo, "switch", "-qc", "other")
    blocked = rf.resume(repo)
    assert blocked.action == "blocked" and "branch main" in blocked.reason
    (repo / cp.PATH).write_text("{", encoding="utf-8")
    assert rf.resume(repo).action == "ask"


@pytest.mark.parametrize("remote, said", [
    (None, "unknown"), ({"tag": "v2"}, "unknown"), ({"tag": "v1", "run": "queued"}, "queued"),
    ({"tag": "v1", "run": "failure"}, "failed"),
    ({"tag": "v1", "run": "success"}, "unknown"),
    ({"tag": "v1", "release": {"tagName": "v1", "isDraft": True, "publishedAt": None}, "run": "in_progress"}, "queued"),
    ({"tag": "v1", "release": {"tagName": "v1", "isDraft": False, "publishedAt": "2027-01-01"}}, "distribution pending"),
    ({"tag": "v1", "release": {"tagName": "v1", "isDraft": False, "publishedAt": "2027-01-01"}, "distribution_done": True}, "published"),
])
def test_shipment_status_needs_matching_evidence(repo, remote, said):
    # DEV-416 AC-5
    assert rf.shipment_status("v1", remote) == said
    assert not (repo / cp.PATH).exists()


def test_the_step_command_leaves_a_checkpoint_another_session_follows(repo, capsys):
    # DEV-416 AC-1 AC-3
    import json

    from agtoosa.cli.main import main
    from agtoosa.workflow import autopilot

    autopilot.set_mode(repo)

    def step(*words):
        assert main(["-C", str(repo), "next", "step", *words, "--json"]) == 0
        return json.loads(capsys.readouterr().out)["action"]

    assert step("add a footer") == "edit" and step("continue") == "edit"
    (repo / "footer.py").write_text("x = 1\n", encoding="utf-8")
    assert step("continue") == "verify"
    assert step("add a footer", "--edited", "--verification", "passed", "--reconciled") == "done"
    assert not (repo / cp.PATH).exists()
