"""Finding the commit a branch started from, and downloading it when it is missing (DEV-317)."""

import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from agtoosa.workflow import change_base as cb


def git(root: Path, *argv: str) -> str:
    return subprocess.run(["git", *argv], cwd=root, check=True, capture_output=True, text=True).stdout.strip()


def write(root: Path, name: str, text: str = "x\n") -> None:
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text, encoding="utf-8")


def commit(root: Path, message: str) -> str:
    git(root, "add", "-A")
    git(root, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", message)
    return git(root, "rev-parse", "HEAD")


def branched(root: Path) -> str:
    """``main`` with three commits and ``feat`` that left it at the second. Returns that second commit."""
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    write(root, "one.py")
    commit(root, "one")
    write(root, "two.py")
    start = commit(root, "two")
    git(root, "switch", "-qc", "feat")
    write(root, "mine.py")
    commit(root, "mine")
    git(root, "switch", "-q", "main")
    write(root, "theirs.py")
    commit(root, "theirs")
    git(root, "switch", "-q", "feat")
    return start


def latest_commit_only(tmp_path: Path) -> Path:
    """What a CI checkout of ``feat`` holds by default."""
    clone = tmp_path / "ci"
    clone.mkdir()
    git(clone, "init", "-q", "-b", "work")
    git(clone, "remote", "add", "origin", (tmp_path / "up").as_uri())
    git(clone, "fetch", "-q", "--depth", "1", "origin", "feat")
    git(clone, "checkout", "-q", "--detach", "FETCH_HEAD")
    return clone


@pytest.fixture
def no_fetch(monkeypatch):
    def refuse(*_args):
        raise AssertionError("nothing should be downloaded here")
    monkeypatch.setattr(cb, "_fetch", refuse)


@pytest.mark.parametrize("ref", ["origin/main", "main", "refs/remotes/origin/main"])
def test_missing_history_is_downloaded(tmp_path, ref):
    # DEV-317 AC-4
    start = branched(tmp_path / "up")
    clone = latest_commit_only(tmp_path)
    found = cb.find_change_base(clone, ref)
    assert found.commit == start and found.reason == ""
    assert git(clone, "rev-parse", f"{found.ref}^{{commit}}") == git(tmp_path / "up", "rev-parse", "main")


def test_a_commit_before_head_only_needs_the_history(tmp_path):
    # DEV-317 AC-4
    start = branched(tmp_path / "up")
    assert cb.find_change_base(latest_commit_only(tmp_path), "HEAD~1").commit == start


def test_nothing_is_downloaded_when_the_history_is_here(tmp_path, no_fetch):
    # DEV-317 AC-4
    start = branched(tmp_path / "up")
    git(tmp_path, "clone", "-q", str(tmp_path / "up"), "full")
    assert cb.find_change_base(tmp_path / "full", "origin/main").commit == start
    assert cb.find_change_base(tmp_path / "up", "main").commit == start
    assert cb.find_change_base(tmp_path / "up", "HEAD").reason == ""


def test_the_download_changes_no_file_branch_or_tag_and_runs_no_hook(tmp_path):
    # DEV-317 AC-5
    branched(tmp_path / "up")
    git(tmp_path / "up", "tag", "v1", "main")
    clone = latest_commit_only(tmp_path)
    write(clone, "draft.py")
    hook = clone / ".git" / "hooks" / "reference-transaction"
    write(clone, ".git/hooks/reference-transaction", "#!/bin/sh\ntouch hook-ran\n")
    hook.chmod(0o755)

    def state():
        return (git(clone, "rev-parse", "HEAD"), git(clone, "for-each-ref", "refs/heads", "refs/tags"),
                git(clone, "status", "--porcelain"))
    before = state()
    assert cb.find_change_base(clone, "origin/main").commit
    assert state() == before and not (clone / "hook-ran").exists()


def test_the_download_cannot_ask_a_question(tmp_path, monkeypatch):
    # DEV-317 AC-5
    seen = {}

    def start(cmd, **kw):
        seen.update(kw, cmd=cmd)
        return MagicMock(**{"wait.side_effect": lambda timeout: seen.update(timeout=timeout) or 0})
    monkeypatch.setattr(cb.subprocess, "Popen", start)
    assert cb._fetch(tmp_path, ["origin"]) == ""
    assert seen["env"]["GIT_TERMINAL_PROMPT"] == "0" and seen["env"]["GCM_INTERACTIVE"] == "never"
    assert seen["stdin"] == subprocess.DEVNULL and seen["start_new_session"] and seen["timeout"] == 120
    assert "--no-tags" in seen["cmd"] and "--no-recurse-submodules" in seen["cmd"]


def test_a_download_that_hangs_is_stopped(tmp_path, monkeypatch):
    # DEV-317 AC-5
    branched(tmp_path / "up")
    clone = latest_commit_only(tmp_path)
    git(clone, "config", "remote.origin.uploadpack", "sleep 60; git-upload-pack")
    monkeypatch.setattr(cb, "FETCH_SECONDS", 1)
    began = time.monotonic()
    found = cb.find_change_base(clone, "origin/main")
    assert time.monotonic() - began < 20
    assert found.commit == "" and "took longer than 1 seconds" in found.reason


def test_a_missing_branch_gives_a_reason_and_one_download(tmp_path, monkeypatch):
    # DEV-317 AC-6
    branched(tmp_path / "up")
    clone = latest_commit_only(tmp_path)
    real, calls = cb._fetch, []
    monkeypatch.setattr(cb, "_fetch", lambda *a: calls.append(a) or real(*a))
    first = cb.find_change_base(clone, "origin/nope")
    assert first == cb.find_change_base(clone, "origin/nope") and len(calls) == 1
    assert first.commit == "" and "branch 'nope' of 'origin'" in first.reason and "git fetch" in first.reason


def test_the_reason_never_shows_the_remote_address(tmp_path):
    # DEV-317 AC-6
    branched(tmp_path / "up")
    clone = latest_commit_only(tmp_path)
    git(clone, "remote", "set-url", "origin", "file://user:SECRET-TOKEN@localhost/does/not/exist")
    reason = cb.find_change_base(clone, "origin/main").reason
    assert reason and "SECRET" not in reason and "does/not/exist" not in reason


def test_no_remote_and_unrelated_history_give_a_reason_without_a_download(tmp_path, no_fetch):
    # DEV-317 AC-6
    repo = tmp_path / "up"
    branched(repo)
    assert "does not exist here" in cb.find_change_base(repo, "nope").reason
    git(repo, "switch", "-q", "--orphan", "other")
    write(repo, "new.py")
    commit(repo, "unrelated")
    assert "share no history" in cb.find_change_base(repo, "main").reason


@pytest.mark.parametrize("ref", ["--upload-pack=touch pwned", "-x"])
def test_a_ref_that_looks_like_an_option_is_refused(tmp_path, no_fetch, ref):
    # DEV-317 AC-6
    branched(tmp_path / "up")
    assert "not a branch" in cb.find_change_base(tmp_path / "up", ref).reason


def test_a_ref_cannot_name_where_the_download_is_written(tmp_path):
    # DEV-317 AC-5
    branched(tmp_path / "up")
    clone = latest_commit_only(tmp_path)
    cb.find_change_base(clone, "origin/main:refs/heads/work")
    assert git(clone, "for-each-ref", "refs/heads") == ""


def test_outside_git_there_is_neither_a_base_nor_a_reason(tmp_path, no_fetch):
    assert cb.find_change_base(tmp_path, "origin/main") == ("", "", "origin/main")


@pytest.mark.parametrize("module", ["workflow.change_base", "workflow.spec_drift", "review.guard", "review.pr_bot",
                                    "review.intelligence", "security.approvals"])
def test_each_module_can_be_the_first_one_loaded(module):
    # DEV-317 AC-9: a graph build loads spec_drift first, the push check loads guard first
    done = subprocess.run([sys.executable, "-c", f"import agtoosa.{module}"], capture_output=True, text=True,
                          cwd=Path(__file__).resolve().parents[1])
    assert done.returncode == 0, done.stderr[-600:]
