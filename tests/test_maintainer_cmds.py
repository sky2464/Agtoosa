"""DEV-338: repository upkeep commands. GitHub is a stand-in object; nothing here uses the network."""

import datetime
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from agtoosa.cli import ops_cmds
from agtoosa.cli.main import main
from agtoosa.workflow import repo_upkeep
from cli_capture import make_workspace

REPO = Path(__file__).resolve().parent.parent
FIXTURE = REPO / "tests" / "fixtures" / "cursor_intake"
NOW = datetime.datetime(2026, 12, 30, tzinfo=datetime.timezone.utc)


class Hub:
    """Answers the ``gh`` calls the commands make and records every call that would write."""

    def __init__(self):
        self.info = {"default_branch": "main", "full_name": "me/app", "description": "Text", "homepage": "", "visibility": "public",
                     "has_issues": True, "has_wiki": False, "has_projects": True, "has_discussions": False, "topics": ["cli", "python"]}
        self.labels, self.branches, self.pulls, self.writes = [], [], [], []
        self.refuse = ""
        self.moved = {}

    def __call__(self, argv, text):
        assert isinstance(argv, list) and argv[0] == "gh"
        if argv[1] == "repo":
            return 0, "me/app\n"
        if "-X" in argv:
            method, path = argv[argv.index("-X") + 1:][:2]
            if self.refuse and self.refuse in path + text:
                return 1, ""
            self.writes.append((method, path, json.loads(text) if text else None))
            return 0, ""
        path = next(a for a in argv[2:] if a.startswith("repos/"))
        if self.refuse and self.refuse in path:
            return 1, ""
        if "/labels" in path:
            rows = self.labels
        elif "/branches/" in path:
            name = path.split("/branches/")[1]
            row = next(b for b in self.branches if b["name"] == name)
            rows = [{"protected": row["protected"], "sha": row["sha"], **self.moved.get(name, {})}]
        elif "/branches" in path:
            rows = self.branches
        elif "/pulls" in path:
            rows = self.pulls
        else:
            rows = [self.info]
        return 0, "\n".join(json.dumps(r) for r in rows)

    def merged(self, name, days=60, sha="s", tip=None, protected=False, **pull):
        when = (NOW - datetime.timedelta(days=days)).isoformat().replace("+00:00", "Z")
        self.branches.append({"name": name, "sha": tip or sha, "protected": protected})
        self.pulls.append({"number": len(self.pulls) + 1, "state": "closed", "merged_at": when, "head": name, "sha": sha, "base": "main",
                           "own": True, **pull})


@pytest.fixture
def hub():
    return Hub()


@pytest.fixture
def ws(tmp_path, monkeypatch, hub):
    monkeypatch.setattr(ops_cmds, "_gh_call", hub)
    root = make_workspace(tmp_path)
    (root / ".agtoosa").mkdir()
    (root / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
    return root


def cli(capsys, root, *argv):
    code = main(["-C", str(root), "maintainer", *argv])
    out = capsys.readouterr()
    return code, out.out, out.err


def declare(root, name, **data):
    (root / "docs" / name).write_text(json.dumps({"version": 1, **data}), encoding="utf-8")


def want_labels(root):
    declare(root, "github-labels.json", labels=[
        {"name": "bug", "color": "D73A4A", "description": "Broken"},
        {"name": "help wanted", "color": "#008672", "description": "Join in"},
        {"name": "same", "color": "ffffff", "description": ""}])


# --- DEV-338 AC-1: labels ----------------------------------------------------------------------------

def test_labels_dry_run_writes_nothing(ws, hub, capsys):
    """DEV-338 AC-1"""
    want_labels(ws)
    hub.labels = [{"name": "Help Wanted", "color": "ededed", "description": None}, {"name": "same", "color": "FFFFFF", "description": None},
                  {"name": "mine", "color": "000000", "description": "keep"}]
    code, out, _ = cli(capsys, ws, "labels")
    assert code == 0 and hub.writes == []
    assert "bug (#d73a4a)" in out and "help wanted: name, color, description" in out
    assert "Dry run" in out and "1 other label(s)" in out


def test_labels_apply_creates_and_updates_but_never_deletes(ws, hub, capsys):
    """DEV-338 AC-1"""
    want_labels(ws)
    hub.labels = [{"name": "Help Wanted", "color": "ededed", "description": None}, {"name": "same", "color": "ffffff", "description": ""},
                  {"name": "mine", "color": "000000", "description": "keep"}]
    code, out, _ = cli(capsys, ws, "labels", "--apply", "--json")
    assert code == 0 and json.loads(out)["written"] == ["bug", "help wanted"]
    assert hub.writes == [
        ("POST", "repos/me/app/labels", {"name": "bug", "color": "d73a4a", "description": "Broken"}),
        ("PATCH", "repos/me/app/labels/Help%20Wanted", {"new_name": "help wanted", "color": "008672", "description": "Join in"})]


def test_a_refused_label_says_what_was_already_written(ws, hub, capsys):
    """DEV-338 AC-1"""
    want_labels(ws)
    hub.refuse = "help wanted"
    code, _, err = cli(capsys, ws, "labels", "--apply")
    assert code == 3 and "'help wanted'" in err and "written before it: bug" in err


@pytest.mark.parametrize("labels,said", [
    ([], "non-empty"), ([{"name": ""}], "needs a name"), ([{"name": "x", "color": "red"}], "hex color"),
    ([{"name": "x", "color": "ffffff"}, {"name": "X", "color": "ffffff"}], "listed twice")])
def test_a_bad_labels_file_is_refused(ws, hub, capsys, labels, said):
    """DEV-338 AC-1"""
    declare(ws, "github-labels.json", labels=labels)
    code, _, err = cli(capsys, ws, "labels", "--apply")
    assert code == 3 and said in err and hub.writes == []


def test_missing_broken_and_unversioned_files_are_refused(ws, capsys):
    """DEV-338 AC-1"""
    path = ws / "docs" / "github-labels.json"
    for text, said in ((None, "cannot read"), ("{", "not valid JSON"), ('{"version": 2}', '"version": 1'), (" " * 500_001, "larger than")):
        if text is not None:
            path.write_text(text, encoding="utf-8")
        code, _, err = cli(capsys, ws, "labels")
        assert code == 3 and said in err


# --- DEV-338 AC-2: settings ----------------------------------------------------------------------------

def test_settings_that_match_pass_and_extra_topics_are_fine(ws, hub, capsys):
    """DEV-338 AC-2"""
    hub.info["homepage"] = None
    declare(ws, "github-surface-manifest.json", settings={"description": "Text", "homepage": "", "has_wiki": False}, topics=["cli"])
    code, out, _ = cli(capsys, ws, "surface-audit")
    assert code == 0 and "matches" in out and hub.writes == []


def test_drift_fails_and_changes_nothing(ws, hub, capsys):
    """DEV-338 AC-2"""
    hub.info.pop("has_wiki")
    declare(ws, "github-surface-manifest.json", settings={"description": "Other", "has_wiki": False}, topics=["cli", "graph"])
    code, out, _ = cli(capsys, ws, "surface-audit")
    assert code == 1 and hub.writes == []
    assert 'should be "Other", is "Text"' in out and "has_wiki" in out and "topics: missing graph" in out
    code, out, _ = cli(capsys, ws, "surface-audit", "--json")
    assert code == 1 and {d["setting"] for d in json.loads(out)["drift"]} == {"description", "has_wiki", "topics"}


def test_surface_audit_refuses_apply_and_unknown_settings(ws, hub, capsys):
    """DEV-338 AC-2"""
    declare(ws, "github-surface-manifest.json", settings={"descripton": "typo"})
    assert "unknown setting(s) descripton" in cli(capsys, ws, "surface-audit")[2]
    code, _, err = cli(capsys, ws, "surface-audit", "--apply")
    assert code == 3 and "only compares" in err and hub.writes == []


def test_this_repository_declares_valid_labels_and_settings():
    """DEV-338 AC-1, DEV-338 AC-2"""
    assert len(repo_upkeep.wanted_labels(REPO)) > 10
    manifest = json.loads((REPO / "docs" / "github-surface-manifest.json").read_text(encoding="utf-8"))
    live = {**manifest["settings"], "topics": manifest["topics"]}
    assert repo_upkeep.surface_drift(manifest, live) == []


# --- DEV-338 AC-3: branches ----------------------------------------------------------------------------

def crowd(hub):
    hub.branches.append({"name": "main", "sha": "s", "protected": True})
    hub.merged("feat/old")
    hub.merged("main")
    hub.merged("release", protected=True)
    hub.merged("feat/new", days=3)
    hub.merged("feat/more-work", tip="later")
    hub.merged("-rf")
    hub.merged("a/../b")
    hub.merged("fork-name", own=False)
    hub.merged("closed-only", merged_at=None)
    hub.merged("stacked", base="feat/other")
    hub.merged("base-of-open")
    hub.merged("reopened")
    hub.branches.append({"name": "never-merged", "sha": "x", "protected": False})
    for head, base in (("next", "base-of-open"), ("reopened", "main")):
        hub.pulls.append({"number": 90, "state": "open", "merged_at": None, "head": head, "sha": "s", "base": base, "own": True})


def test_only_old_merged_unprotected_branches_are_deleted(hub):
    """DEV-338 AC-3"""
    crowd(hub)
    res = repo_upkeep.branches_run("me/app", hub, write=True, now=NOW)
    assert hub.writes == [("DELETE", "repos/me/app/git/refs/heads/feat/old", None)] and res["deleted"] == ["feat/old"]
    assert {b["name"]: b["reason"] for b in res["kept"]} == {
        "release": "protected", "feat/new": "merged less than 30 days ago", "feat/more-work": "has commits after the merge",
        "-rf": "unusual name, delete it by hand", "a/../b": "unusual name, delete it by hand",
        "base-of-open": "used by an open pull request", "reopened": "used by an open pull request"}


def test_the_default_branch_stays_even_when_unprotected(hub):
    """DEV-338 AC-3"""
    hub.merged("main")
    assert repo_upkeep.branches_run("me/app", hub, write=True, now=NOW)["deleted"] == [] and hub.writes == []
    hub.info["default_branch"] = None
    with pytest.raises(repo_upkeep.UpkeepError, match="default branch"):
        repo_upkeep.branches_run("me/app", hub, write=True, now=NOW)


def test_days_sets_the_age_and_a_dry_run_deletes_nothing(ws, hub, capsys):
    """DEV-338 AC-3"""
    hub.merged("feat/a", merged_at="2020-01-01T00:00:00Z")
    code, out, _ = cli(capsys, ws, "branches")
    assert code == 0 and "feat/a" in out and "Dry run" in out and hub.writes == []
    code, out, _ = cli(capsys, ws, "branches", "--days", "36500")
    assert code == 0 and "No merged branch" in out
    assert cli(capsys, ws, "branches", "--days", "-1")[0] == 3
    code, out, _ = cli(capsys, ws, "branches", "--apply")
    assert code == 0 and "Deleted 1" in out and len(hub.writes) == 1


@pytest.mark.parametrize("change", [{"sha": "pushed"}, {"protected": True}])
def test_a_branch_that_changes_while_running_is_kept(hub, change):
    """DEV-338 AC-3"""
    hub.merged("a")
    hub.merged("b")
    hub.moved["b"] = change
    with pytest.raises(repo_upkeep.UpkeepError, match="b changed while this ran; deleted before it: a"):
        repo_upkeep.branches_run("me/app", hub, write=True, now=NOW)
    assert [w[1] for w in hub.writes] == ["repos/me/app/git/refs/heads/a"]


def test_unreadable_pull_requests_stop_the_cleanup(ws, hub, capsys):
    """DEV-338 AC-3"""
    crowd(hub)
    hub.refuse = "/pulls"
    code, _, err = cli(capsys, ws, "branches", "--apply")
    assert code == 3 and "pull requests" in err and hub.writes == []


# --- the gh call itself ----------------------------------------------------------------------------------

@pytest.mark.parametrize("name", ["--help/x", "me", "me/app/x", "me/app;ls"])
def test_an_odd_repository_name_never_reaches_gh(ws, capsys, name):
    code, _, err = cli(capsys, ws, "branches", f"--repo={name}")
    assert code == 3 and "owner/name" in err


def test_missing_and_slow_gh_are_explained_and_noted(tmp_path, monkeypatch, capsys):
    root = make_workspace(tmp_path)
    (root / ".agtoosa").mkdir()

    def fail_with(exc):
        def fake(argv, **kwargs):
            assert isinstance(argv, list) and not kwargs.get("shell") and kwargs["timeout"]
            raise exc
        return fake

    for exc, said in ((FileNotFoundError(), "cli.github.com"), (subprocess.TimeoutExpired("gh", 1), "120 seconds")):
        monkeypatch.setattr(ops_cmds.subprocess, "run", fail_with(exc))
        code, _, err = cli(capsys, root, "branches")
        assert code == 3 and said in err
    noted = [json.loads(line) for line in (root / ".agtoosa" / "commands.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [n["command"] for n in noted] == ["maintainer branches"] * 2


# --- DEV-338 AC-4: readiness -----------------------------------------------------------------------------

def test_readiness_is_the_launch_checklist(ws, capsys):
    """DEV-338 AC-4"""
    for folder in (ws, REPO):
        code, out, _ = cli(capsys, folder, "readiness", "--json")
        same = main(["-C", str(folder), "ship", "all", "--readiness", "--json"])
        assert code == same and json.loads(out) == json.loads(capsys.readouterr().out)


# --- DEV-338 AC-5: Cursor --------------------------------------------------------------------------------

def test_the_cursor_adapter_installs_into_a_project_that_has_its_own_rules(tmp_path, capsys):
    """DEV-338 AC-5"""
    root = tmp_path / "shop"
    shutil.copytree(FIXTURE, root)
    own = root / ".cursor" / "rules" / "team.mdc"
    before = own.read_bytes()
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    for _ in range(2):
        assert main(["-C", str(root), "adapters", "install", "cursor"]) == 0
    rule = (root / ".cursor" / "rules" / "agtoosa.mdc").read_text(encoding="utf-8")
    assert rule.startswith("---\n") and "globs: *" in rule and rule.count("AGTOOSA_AGENT_RULES_START") == 1
    assert own.read_bytes() == before
    assert main(["-C", str(root), "setup", "-t", "cursor"]) == 0
    assert (root / ".cursor" / "commands" / "ag.md").is_file() and own.read_bytes() == before
