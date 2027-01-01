"""DEV-365: plan.json merges by story, and update merges credit the branch author."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import plan_merge as pm
from agtoosa.workflow import planning

ROOT = Path(__file__).resolve().parents[1]
PATH = "docs/plan/plan.json"


def story(title, status="done"):
    return {"actual": 1.0, "depends_on": [], "origins": {"status": "sync", "title": "sync"}, "status": status,
            "synced": {"depends_on": [], "status": status, "title": title}, "title": title}


def plan(**stories):
    return planning.dump({"holidays": [], "people": {}, "version": 1,
                          "stories": {k.replace("_", "-"): v for k, v in stories.items()}})


BASE = plan(DEV_1=story("One", "ready"))


def test_new_stories_from_both_sides_are_kept_whole():
    # DEV-365 AC-1
    ours = plan(DEV_1=story("One", "ready"), DEV_3=story("Three"))
    theirs = plan(DEV_1=story("One"), DEV_2=story("Two"))
    text, clean = pm.merge_text(BASE, ours, theirs, PATH)
    assert clean and text == plan(DEV_1=story("One"), DEV_2=story("Two"), DEV_3=story("Three"))
    assert pm.merge_text(BASE, theirs, ours, PATH) == (text, True)


def test_a_done_status_wins_and_a_removed_story_stays_removed():
    # DEV-365 AC-1
    done, active = plan(DEV_1=story("One")), plan(DEV_1=story("One", "in-progress"))
    assert pm.merge_text(BASE, active, done, PATH) == (done, True)
    assert pm.merge_text(BASE, plan(), BASE, PATH) == (plan(), True)


@pytest.mark.parametrize("ours,theirs", [
    (plan(DEV_1=story("A")), plan(DEV_1=story("B"))),
    (plan(), plan(DEV_1=story("Changed"))),
    (BASE, "{broken"),
    (BASE, '{"stories": {"DEV-1": {}, "DEV-1": {}}}\n'),
], ids=["same-value", "delete-and-change", "not-json", "repeated-key"])
def test_what_a_person_must_decide_stays_a_conflict(ours, theirs):
    # DEV-365 AC-2
    assert pm.merge_text(BASE, ours, theirs, PATH)[1] is False
    assert pm.merge_text(BASE, theirs, ours, PATH)[1] is False


def git(root, *args, name="Branch Author"):
    done = subprocess.run(["git", "-C", str(root), "-c", f"user.name={name}", "-c", "user.email=author@example.com", *args],
                          capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """main and branch ``work`` each add a story to plan.json."""
    for key in [k for k in os.environ if k.startswith(("GIT_", "BASH_"))]:
        monkeypatch.delenv(key)  # the caller's git identity or shell setup must not decide the result
    root = tmp_path / "repo"
    (root / "docs/plan").mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    (root / PATH).write_text(BASE, encoding="utf-8", newline="\n")
    assert main(["-C", str(root), "merge-driver", "install"]) == 0
    assert f"{PATH} merge=agtoosa-plan" in (root / ".gitattributes").read_text(encoding="utf-8")
    git(root, "config", "merge.agtoosa-plan.driver", f'"{sys.executable}" -m agtoosa merge-driver run %O %A %B %P')
    monkeypatch.setenv("PYTHONPATH", str(ROOT))
    git(root, "add", "-A")
    git(root, "commit", "-qm", "base")
    git(root, "checkout", "-qb", "work")
    (root / PATH).write_text(plan(DEV_1=story("One", "ready"), DEV_3=story("Three")), encoding="utf-8", newline="\n")
    git(root, "commit", "-qam", "work")
    git(root, "checkout", "-q", "main")
    (root / PATH).write_text(plan(DEV_1=story("One", "ready"), DEV_2=story("Two")), encoding="utf-8", newline="\n")
    git(root, "commit", "-qam", "main", name="Main Author")
    return root


def test_git_merges_the_plan_file(repo):
    # DEV-365 AC-1
    git(repo, "merge", "-q", "--no-edit", "work")
    assert set(json.loads((repo / PATH).read_text(encoding="utf-8"))["stories"]) == {"DEV-1", "DEV-2", "DEV-3"}


@pytest.mark.skipif(os.name == "nt" or not shutil.which("bash"), reason="runs the Linux workflow's bash script")
@pytest.mark.parametrize("token,clean", [("true", False), ("", False), ("true", True), ("", True)])
def test_the_update_merge_is_authored_by_the_branch_author(repo, tmp_path, token, clean):
    # DEV-365 AC-3
    # DEV-400 AC-5: without a token that starts checks, a branch GitHub can already merge keeps its commit
    if clean:
        git(repo, "checkout", "-q", "work")
        (repo / PATH).write_text(BASE, encoding="utf-8", newline="\n")
        (repo / "other.txt").write_text("x\n", encoding="utf-8")
        git(repo, "add", "-A")
        git(repo, "commit", "-qm", "no plan change")
        git(repo, "checkout", "-q", "main")
    before = git(repo, "rev-parse", "work")
    flow = (ROOT / ".github/workflows/agtoosa-pr-heal.yml").read_text(encoding="utf-8")
    assert "agtoosa-bot" not in flow
    lines = flow.split("run: |\n")[-1].splitlines()
    script = "\n".join(line[10:] for line in lines).replace("python -m agtoosa", f'\\"{sys.executable}\\" -m agtoosa')
    script = script.replace('export PYTHONPATH="$PWD"\n', "")
    origin = tmp_path / "origin.git"
    git(repo, "clone", "-q", "--bare", ".", str(origin))
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "fetch", "-q", "origin")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "gh").write_text("#!/bin/sh\necho '7 work'\n", encoding="utf-8")
    (bin_dir / "gh").chmod(0o755)
    summary = tmp_path / "summary.md"
    env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}", "GITHUB_STEP_SUMMARY": str(summary), "REPO": "o/r", "STARTS_CHECKS": token,
           "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}
    done = subprocess.run(["bash", "-c", script], cwd=repo, env=env, capture_output=True, text=True, encoding="utf-8")
    assert done.returncode == 0, done.stderr
    text = summary.read_text(encoding="utf-8")
    if clean:
        kept = git(origin, "rev-parse", "work") == before
        assert ("merges cleanly, left alone" in text, kept) == ((True, True) if not token else (False, False)), text + done.stderr
        return
    assert ("| #7 | took in main |" if token else "| #7 | took in main; push a commit to start its checks |") in text, done.stderr
    assert git(origin, "log", "-1", "--format=%an <%ae> %cn %p", "work").startswith(
        "Branch Author <author@example.com> Branch Author ")
    authors = git(origin, "log", "--format=%an", "main..work").splitlines()
    assert authors == ["Branch Author", "Branch Author"]
    assert len(json.loads(git(origin, "show", f"work:{PATH}"))["stories"]) == 3
