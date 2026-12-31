"""DEV-389 AC-1 and DEV-389 AC-2: exercise real Git refs, policy, and restart."""

import subprocess

import pytest

from agtoosa.workflow import autonomy, verified_loop as loop


def git(path, *args):
    return subprocess.check_output(["git", *args], cwd=path, text=True).strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    (tmp_path / "home").mkdir()
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("USERPROFILE", str(tmp_path / "home"))
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-b", "main")
    git(root, "config", "user.email", "fixture@example.org")
    git(root, "config", "user.name", "Fixture")
    (root / ".gitignore").write_text(".agtoosa/\n")
    (root / "base").write_text("unchanged")
    git(root, "add", ".")
    git(root, "commit", "-m", "init")
    tree = root / ".agtoosa/lanes/dev-1-story"
    git(root, "worktree", "add", "-b", "agtoosa/story/DEV-1", str(tree))
    archive = tree / "docs/archive/specs/spec-DEV-1-test.md"
    archive.parent.mkdir(parents=True)
    archive.write_text("# DEV-1: Fixture\n")
    monkeypatch.setattr(loop.approvals, "_key_path", lambda: tmp_path / "key")
    loop.approvals.create(root, "DEV-1", "spec", archive, "operator")
    (tree / "output").write_text("work")
    git(tree, "add", "output", "docs")
    git(tree, "commit", "-m", "work")
    return root, tree


def proof(state):
    item = {"passed": True, "revision": state["revision"]}
    return {"tests": [dict(item, story="DEV-1", criterion="AC-1", test="test_ok")],
            "architecture": item, "ci": item, "review": dict(item, reviewer="other")}


def candidate(root, tree, version=""):
    return dict(story="DEV-1", spec="spec-DEV-1-test.md", branch="refs/heads/main", base=git(root, "rev-parse", "HEAD"),
                revision=git(tree, "rev-parse", "HEAD"), version=version,
                builders=["one", "two"], criteria=["AC-1"], stage="candidate")


@pytest.mark.parametrize("block", ["ci", "alias", "pause", "dirty", "head", "permission", "branch", "revoked"])
def test_gate_checks_again_immediately_before_integration(repo, block):
    # DEV-389 AC-2
    root, tree = repo
    state = candidate(root, tree)
    autonomy.set_policy(root, "full-auto", permissions=["integrate"])

    def driver(action, cwd, data):
        result = proof(data)
        if block == "ci":
            result["ci"] = {"passed": True, "revision": "old"}
        elif block == "alias":
            result["review"]["reviewer"] = "TWO"
        elif block == "pause":
            autonomy.control(root, "pause")
        elif block == "dirty":
            (root / "base").write_text("user")
        elif block == "head":
            git(tree, "commit", "--allow-empty", "-m", "changed")
        elif block == "permission":
            autonomy.set_policy(root, "observe")
        elif block == "revoked":
            loop.approvals.revoke(root, "DEV-1", "spec")
        else:
            git(root, "checkout", "-b", "different")
        return result

    with pytest.raises(ValueError):
        loop.integrate(root, state, "default", driver)
    assert git(root, "rev-parse", "main") == state["base"]
    assert not (root / "output").exists()


def test_release_requires_separate_grant_and_confirmed_receipt(repo):
    # DEV-389 AC-2
    root, tree = repo
    state = candidate(root, tree, "1.2.3")
    autonomy.set_policy(root, "full-auto", permissions=["integrate"])
    with pytest.raises(ValueError):
        loop.integrate(root, state, "default", lambda *args: proof(state))
    assert git(root, "rev-parse", "HEAD") == state["base"]
    autonomy.set_policy(root, "full-auto", permissions=["integrate", "publish"])
    calls = []

    def driver(action, cwd, data):
        calls.append(action)
        if action == "verify":
            return proof(data)
        return {"revision": "old", "version": data["version"], "published": True}

    with pytest.raises(ValueError):
        loop.integrate(root, state, "default", driver)
    assert calls == ["verify", "verify", "publish"]
    assert autonomy.load_checkpoint(root)["stage"] == "publishing"
    assert git(root, "rev-parse", "main") == state["revision"]


def test_resume_candidate_does_not_rebuild(repo):
    # DEV-389 AC-1
    root, tree = repo
    state = candidate(root, tree)
    autonomy.set_policy(root, "full-auto", permissions=["integrate"])
    autonomy.save_checkpoint(root, state)
    loop.integrate(root, autonomy.load_checkpoint(root), "default", lambda *args: proof(state))
    assert (root / "output").read_text() == "work"
    assert autonomy.load_checkpoint(root)["stage"] == "integrated"


def test_dependency_selection_never_skips_blockers():
    # DEV-389 AC-1
    from agtoosa.workflow.next_router import Story
    a = Story("DEV-1", "first", depends_on=["DEV-2"])
    b = Story("DEV-2", "second")
    assert loop.choose([a, b], set()).id == b.id
    with pytest.raises(ValueError):
        loop.choose([a], set())
    assert loop.choose([a], {b.id}) == a
    b.depends_on = [a.id]
    with pytest.raises(ValueError):
        loop.choose([a, b], set())


def test_no_driver_from_repository(repo):
    root, _ = repo
    with pytest.raises(ValueError):
        loop.Driver(root, str(root / "base"))


def test_confirmed_release_is_not_republished(repo, monkeypatch):
    # DEV-389 AC-1, DEV-389 AC-2
    root, tree = repo
    state = dict(candidate(root, tree, "1.2.3"), until="release", driver="fixture")
    autonomy.set_policy(root, "full-auto", permissions=["integrate", "publish"])
    autonomy.save_checkpoint(root, state)
    events = []

    class Operator:
        identity = "fixture"

        def __call__(self, action, cwd, data):
            events.append(action)
            if action == "verify":
                return proof(data)
            assert cwd == root
            return {"version": "1.2.3", "revision": data["revision"], "published": True}

    monkeypatch.setattr(loop, "Driver", lambda *args: Operator())
    for _ in range(2):
        assert loop.run_queue(root, "release", "fixture")["status"] == "released"
    assert events == ["verify", "verify", "publish"]
    git(root, "commit", "--allow-empty", "-m", "changed")
    with pytest.raises(ValueError, match="changed"):
        loop.run_queue(root, "release", "fixture")
