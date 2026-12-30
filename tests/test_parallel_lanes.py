"""Safe parallel builds: package table, waves, lane gate, handoff packs and the queue column (DEV-340)."""

import json
import subprocess
import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import interchange as ix
from agtoosa.workflow import lane_gate as lg
from agtoosa.workflow import next_router as nr
from agtoosa.workflow import plan_sync as ps
from agtoosa.workflow import ship_phase as ship
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import spec_quality as sq
from agtoosa.workflow import work_packages as wp

SPEC = "docs/specs/spec-DEV-940-sample.md"
SECRET = "ghp_" + "a1B2" * 9
HEAD = """# DEV-940: Sample

> **Status:** Build-ready

## 1. Goal Contract

- Outcome: works
- Success proof: tests pass

## 2. Acceptance Criteria

- **AC-1**: The command prints one.

## 3. Tasks

- [ ] **Task 1**: one, in `pkg/one.py`
- [ ] **Task 2**: two, in `pkg/two.py`
- [ ] **Task 3**: main, in `pkg/main.py`

"""
TABLE = """## Work Packages

| id | tasks | depends_on | owned_files | verification | role | tier |
|----|-------|------------|-------------|--------------|------|------|
| WP-1 | 1 | - | `pkg/one.py`, `tests/test_one.py` | `git grep -q one -- pkg/one.py` | builder | fast |
| WP-2 | 2 | none | `pkg/two.py` | `git grep -q two -- pkg/two.py` | tester | deep |
| WP-3 | 3 | WP-1, WP-2 | `pkg/main.py` | `git --version` | builder | standard |
"""
PLAN = """# Plan

## Next Development Queue

### Wave 1

| # | Story | Title | Issue | Spec | Parallel |
|---|---|---|---|---|---|
| 1 | DEV-940 | Sample | — | [spec](specs/spec-DEV-940-sample.md) |
"""


def git(cwd, *args):
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True).stdout


def passing(tree, timeout, review):
    return True, ""


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.delenv("AGTOOSA_LANES", raising=False)
    root = tmp_path / "repo"
    for folder in ("docs/specs", "pkg", "tests"):
        (root / folder).mkdir(parents=True)
    (root / SPEC).write_text(HEAD + TABLE, encoding="utf-8")
    (root / "docs/Master-Plan.md").write_text(PLAN, encoding="utf-8")
    (root / "pkg/__init__.py").write_text("", encoding="utf-8")
    (root / "pkg/one.py").write_text("import json\n\n\ndef first():\n    return json.dumps(1)\n", encoding="utf-8")
    (root / "pkg/two.py").write_text("def second():\n    return 2\n", encoding="utf-8")
    (root / ".gitignore").write_text(".agtoosa/\n__pycache__/\n", encoding="utf-8")
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.invalid")
    git(root, "config", "core.autocrlf", "false")
    commit(root)
    return root


def commit(where, message="work"):
    git(where, "add", "-A")
    git(where, "commit", "-q", "-m", message)


def packages(root):
    return sm.read(root, "DEV-940")["packages"]


def rewrite(root, old, new):
    path = root / SPEC
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


def lane(root, package):
    return root / wp.LANES / f"dev-940-{package.lower()}"


def change(root, package, path, text):
    target = lane(root, package) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    commit(lane(root, package))


def lane_log(root):
    return [json.loads(line) for line in (root / wp.LANES / "log.jsonl").read_text(encoding="utf-8").splitlines()]


def run(root, *args):
    return main(["-C", str(root), *args])


# ---- the table and check-parallel ------------------------------------------------------------------

def test_the_table_and_the_bullet_form_are_both_read(root):
    # DEV-340 AC-1
    one, two, three = packages(root)
    assert one == {"id": "WP-1", "title": "WP-1", "files": ["pkg/one.py", "tests/test_one.py"], "depends": [], "tasks": ["1"],
                   "verification": ["git grep -q one -- pkg/one.py"], "role": "builder", "tier": "fast"}
    assert two["depends"] == [] and three["depends"] == ["WP-1", "WP-2"]
    (root / SPEC).write_text(HEAD + "## Work packages\n\n- **WP-1**: One | files: a.py | depends: | verify: `git --version` | tier: deep\n",
                             encoding="utf-8")
    assert packages(root) == [{"id": "WP-1", "title": "One", "files": ["a.py"], "depends": [],
                               "verification": ["git --version"], "tier": "deep"}]


def test_a_pipe_inside_a_cell_does_not_shift_the_columns(root):
    rewrite(root, "`git --version`", "`grep 'a\\|b' x`")
    assert packages(root)[2]["verification"] == ["grep 'a|b' x"] and packages(root)[2]["tier"] == "standard"


def test_an_unordered_overlap_is_rejected_with_both_packages_and_the_path(root, capsys):
    # DEV-340 AC-1
    rewrite(root, "`pkg/two.py` |", "`pkg/one.py` |")
    assert run(root, "plan", "check-parallel", "DEV-940") == 1
    out = capsys.readouterr().out
    assert "WP-1 and WP-2 both own pkg/one.py" in out
    rewrite(root, "| WP-2 | 2 | none |", "| WP-2 | 2 | WP-1 |")
    assert run(root, "plan", "check-parallel", "DEV-940") == 0


@pytest.mark.parametrize("old,new,message", [
    ("| WP-2 |", "| ../x |", "must look like WP-1"), ("| WP-2 |", "| WP-1 |", "same id"),
    ("| deep |", "| huge |", "tier must be one of"), ("| tester |", "| wizard |", "unknown role"),
])
def test_a_broken_row_is_reported(root, capsys, old, new, message):
    rewrite(root, old, new)
    assert run(root, "plan", "check-parallel", "DEV-940") == 1
    assert message in capsys.readouterr().out


def test_check_parallel_without_a_graph_never_says_safe(root, capsys):
    # DEV-340 AC-2
    assert run(root, "plan", "check-parallel", "DEV-940") == 0
    out = capsys.readouterr().out
    assert "serial: no code graph" in out and "only file ownership was checked" in out
    assert run(root, "graph", "build") == 0
    capsys.readouterr()
    assert run(root, "plan", "check-parallel", "--all", "--json") == 0
    [res] = json.loads(capsys.readouterr().out)["stories"]
    assert res["parallel"] == "safe" and res["waves"] == [["WP-1", "WP-2"], ["WP-3"]]


def test_check_parallel_needs_a_story_or_all(root):
    assert run(root, "plan", "check-parallel") == 3
    assert run(root, "plan", "check-parallel", "DEV-940", "--all") == 3


def test_packages_coupled_in_the_graph_get_separate_waves_and_a_logged_reason(root, capsys):
    # DEV-340 AC-2
    (root / "pkg/two.py").write_text("from pkg.one import first\n\n\ndef second():\n    return first()\n", encoding="utf-8")
    commit(root)
    assert run(root, "graph", "build") == 0
    capsys.readouterr()
    reason = "WP-1 and WP-2 overlap in the graph at pkg/two.py"
    assert run(root, "plan", "check-parallel", "DEV-940") == 0
    assert reason in capsys.readouterr().out
    assert run(root, "lane", "create", "DEV-940") == 0
    out = capsys.readouterr().out
    assert reason in out and "Wave 1 of 3" in out and lane(root, "WP-1").is_dir() and not lane(root, "WP-2").exists()
    assert any(reason in entry.get("reason", "") and entry.get("package") == "WP-1" for entry in lane_log(root))


def node(path, kind="function", name="f"):
    return {"id": f"{kind}:{path}:{name}", "path": path, "node_type": kind, "name": name}


def edge(a, b, provenance="resolved", **metadata):
    return {"source_id": a["id"], "target_id": b["id"] if b else "func_call:x", "edge_type": "calls",
            "provenance": provenance, "metadata": metadata}


def test_what_counts_as_coupled():
    # DEV-340 AC-2 AC-3
    pk = [{"id": "WP-1", "files": ["a.py"], "depends": []}, {"id": "WP-2", "files": ["b.py"], "depends": []}]
    a, b, app, test, doc = (node(p) for p in ("a.py", "b.py", "app.py", "tests/t.py", "docs/x.md"))
    nodes = [a, b, app, test, doc]
    assert wp.parallel_issues(pk, nodes, [edge(a, b)])[0]["kind"] == "overlap"
    assert wp.parallel_issues(pk, nodes, [edge(app, a), edge(app, b)])[0]["files"] == ["app.py"]
    assert wp.parallel_issues(pk, nodes, [edge(test, a), edge(test, b), edge(doc, a), edge(doc, b)]) == []
    assert wp.parallel_issues(pk, nodes, [edge(a, None, "unresolved")]) == []
    maybe = wp.parallel_issues(pk, nodes, [edge(a, None, "ambiguous", candidates=[b["id"]])])
    assert maybe[0]["kind"] == "unresolved"
    assert wp.parallel_issues(pk, nodes + [node("a.py", "import", "json")], []) == []
    assert wp.parallel_issues(pk, nodes + [node("a.py", "import", "./b")], [])[0]["files"] == ["a.py"]
    pk[1]["depends"] = ["WP-1"]
    assert wp.parallel_issues(pk, nodes, [edge(a, b)]) == []


# ---- lanes and the merge gate ----------------------------------------------------------------------

def test_disjoint_packages_build_side_by_side_and_leave_a_green_tree(root, capsys):
    # DEV-340 AC-3 AC-7
    assert run(root, "graph", "build") == 0
    assert run(root, "lane", "create", "DEV-940") == 0
    assert lane(root, "WP-1").is_dir() and lane(root, "WP-2").is_dir() and not lane(root, "WP-3").exists()
    change(root, "WP-1", "pkg/one.py", "def first():\n    return 'one'\n")
    change(root, "WP-2", "pkg/two.py", "def second():\n    return 'two'\n")
    capsys.readouterr()
    assert run(root, "lane", "merge", "DEV-940") == 0, capsys.readouterr().err  # the real architecture gate
    assert "Merged: WP-1, WP-2" in capsys.readouterr().out
    assert run(root, "lane", "create", "DEV-940") == 0
    change(root, "WP-3", "pkg/main.py", "from pkg.one import first\nfrom pkg.two import second\n\n\ndef both():\n    return first() + second()\n")
    assert lg.merge(root, "DEV-940", cleanup=True, gate=passing) == {"merged": ["WP-3"], "waiting": []}
    subjects = git(root, "log", "--first-parent", "--reverse", "--format=%s").splitlines()
    assert subjects[1:] == ["merge lane dev-940-wp-1", "merge lane dev-940-wp-2", "merge lane dev-940-wp-3"]
    assert run(root, "graph", "build") == 0 and run(root, "review", "--strict") == 0
    assert "- [ ] **Task 1**" in (root / SPEC).read_text(encoding="utf-8")
    assert not lane(root, "WP-1").exists() and git(root, "branch", "--list", "agtoosa/*") == ""
    merged = [e for e in lane_log(root) if e.get("status") == "merged"]
    assert [(e["package"], e["wave"]) for e in merged] == [("WP-1", 1), ("WP-2", 1), ("WP-3", 2)]
    assert all("seconds" in e for e in merged)


@pytest.fixture
def lanes(root):
    lg.open_wave(root, "DEV-940")
    change(root, "WP-1", "pkg/one.py", "one = 1\n")
    change(root, "WP-2", "pkg/two.py", "two = 2\n")
    return root


@pytest.mark.parametrize("path,reason", [
    ("pkg/other.py", "outside the package's files"),           # DEV-340 AC-4
    ("tests/test_two.py", "outside the package's files"),      # DEV-340 AC-4
    ("docs/Master-Plan.md", "is protected"),                   # DEV-340 AC-7
    ("docs/plan/plan.json", "is protected"),                   # DEV-340 AC-7
    (SPEC, "is protected"),                                    # DEV-340 AC-7
])
def test_a_lane_that_changed_a_file_it_does_not_own_is_refused_and_kept(lanes, path, reason):
    change(lanes, "WP-2", path, "changed\n")
    with pytest.raises(wp.LaneError) as caught:
        lg.merge(lanes, "DEV-940", cleanup=True, gate=passing)
    assert reason in str(caught.value) and path in str(caught.value) and "Merged so far: WP-1" in str(caught.value)
    assert lane(lanes, "WP-2").is_dir() and "two = 2" not in (lanes / "pkg/two.py").read_text(encoding="utf-8")


def test_uncommitted_work_is_refused_and_kept(lanes):
    # DEV-340 AC-4
    (lane(lanes, "WP-1") / "notes.txt").write_text("left over", encoding="utf-8")
    with pytest.raises(wp.LaneError, match="uncommitted changes"):
        lg.merge(lanes, "DEV-940", gate=passing)
    assert (lane(lanes, "WP-1") / "notes.txt").is_file()


def test_a_lane_without_commits_is_refused(root):
    lg.open_wave(root, "DEV-940")
    with pytest.raises(wp.LaneError, match="no committed changes"):
        lg.merge(root, "DEV-940", gate=passing)


def test_a_failing_verification_stops_the_waves_after_it(lanes):
    # DEV-340 AC-5
    wp.create(lanes, "DEV-940", "WP-3")
    change(lanes, "WP-3", "pkg/main.py", "main = 3\n")
    change(lanes, "WP-2", "pkg/two.py", "nothing = 0\n")
    with pytest.raises(wp.LaneError) as caught:
        lg.merge(lanes, "DEV-940", gate=passing)
    assert "WP-2 was refused" in str(caught.value) and "failed (exit 1)" in str(caught.value)
    assert str(caught.value).endswith("Merged so far: WP-1")
    assert not (lanes / "pkg/main.py").exists() and git(lanes, "status", "--porcelain") == ""
    assert not (lanes / wp.LANES / "dev-940-merge").exists()
    change(lanes, "WP-2", "pkg/two.py", "two = 2\n")  # fixed: only the open packages merge now
    assert lg.merge(lanes, "DEV-940", gate=passing)["merged"] == ["WP-2", "WP-3"]


def test_a_failing_architecture_review_is_refused(lanes):
    # DEV-340 AC-5
    seen = []

    def gate(tree, timeout, review):
        seen.append(review)
        return False, "architecture gate failed"

    with pytest.raises(wp.LaneError, match="architecture gate failed(.|\n)*Merged so far: nothing"):
        lg.merge(lanes, "DEV-940", gate=gate)
    assert seen[0][:2] == ("ci", "review") and len(seen) == 2


def test_the_real_ci_review_refuses_code_no_spec_owns(root):
    # DEV-340 AC-5
    rewrite(root, "in `pkg/one.py`", "one")
    rewrite(root, "| `pkg/one.py`, `tests/test_one.py` |", "| pkg/one.py |")
    commit(root)
    lg.open_wave(root, "DEV-940")
    change(root, "WP-1", "pkg/one.py", "one = 1\n")
    git(root, "worktree", "remove", "--force", str(lane(root, "WP-2")))
    git(root, "branch", "-D", "agtoosa/lane/dev-940-wp-2")
    with pytest.raises(wp.LaneError, match="architecture gate failed at 'ci review"):
        lg.merge(root, "DEV-940")


def test_the_spec_whose_commands_run_must_be_committed(lanes):
    git(lanes, "rm", "-q", "--cached", SPEC)
    git(lanes, "commit", "-q", "-m", "untrack")
    with pytest.raises(wp.LaneError, match="commit docs/specs"):
        lg.merge(lanes, "DEV-940", gate=passing)


# ---- fallback --------------------------------------------------------------------------------------

def agent(root):
    script = root / ".agtoosa" / "agent.py"
    script.parent.mkdir(exist_ok=True)
    script.write_text(f"open({str(root / 'started')!r}, 'w').close()\n", encoding="utf-8")
    (root / ".agtoosa/dispatch.json").write_text(
        json.dumps({"default": "a", "adapters": {"a": {"argv": [sys.executable, str(script)]}}, "test_command": "git --version"}),
        encoding="utf-8")


@pytest.mark.parametrize("case,command,reason", [
    ("off", ("build", "DEV-940", "--dispatch"), "lanes disabled by AGTOOSA_LANES=off"),
    ("dirty", ("build", "DEV-940", "--dispatch"), "the main tree has uncommitted changes"),
    ("no agent", ("build", "DEV-940", "--dispatch"), "no agent is configured"),
    ("off", ("lane", "create", "DEV-940"), "lanes disabled by AGTOOSA_LANES=off"),
    ("dirty", ("lane", "create", "DEV-940"), "the main tree has uncommitted changes"),
    ("no agent", ("next", "auto", "--story", "DEV-940"), "no agent is configured"),
])
def test_one_fallback_line_and_no_agent_in_the_main_folder(root, capsys, monkeypatch, case, command, reason):
    # DEV-340 AC-6
    if case != "no agent":
        agent(root)
    if case == "off":
        monkeypatch.setenv("AGTOOSA_LANES", "off")
    if case == "dirty":
        (root / "pkg/two.py").write_text("half = 'done'\n", encoding="utf-8")
    assert run(root, *command) == 0
    lines = capsys.readouterr().out.splitlines()
    line = f"Parallel lanes ran sequentially: {reason}."
    assert line in lines and "Next: agtoosa build DEV-940" in lines
    assert [e["message"] for e in lane_log(root)] == [line]
    assert not (root / "started").exists() and not lane(root, "WP-1").exists()


def test_a_story_without_several_packages_dispatches_as_before(root):
    (root / SPEC).write_text(HEAD, encoding="utf-8")
    assert dp.require_lanes(root, "DEV-940") is None
    assert run(root, "build", "DEV-940", "--dispatch") == 1


# ---- handoff packs and secrets ---------------------------------------------------------------------

def test_a_lane_gets_a_redacted_pack_and_no_secret_or_untracked_file(root):
    # DEV-340 AC-8
    rewrite(root, "prints one.", f"prints one, not {SECRET}.")
    (root / "keys").mkdir()
    (root / "keys/server.pem").write_text("tracked by mistake\n", encoding="utf-8")
    commit(root)
    (root / ".env").write_text("TOKEN=1\n", encoding="utf-8")
    (root / "scratch.txt").write_text("untracked\n", encoding="utf-8")
    hook = root / ".git/hooks/post-checkout"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\ncp '{(root / '.env').as_posix()}' .env\n", encoding="utf-8")
    hook.chmod(0o755)
    res = lg.open_wave(root, "DEV-940")
    assert [entry["package"] for entry in res["lanes"]] == ["WP-1", "WP-2"]
    for name in (".env", "scratch.txt", "keys/server.pem"):
        assert not (lane(root, "WP-1") / name).exists(), name
    assert git(lane(root, "WP-1"), "status", "--porcelain") == ""
    pack = (root / res["lanes"][1]["pack"]).read_text(encoding="utf-8")
    assert SECRET not in pack and "AC-1: The command prints one, not [REDACTED" in pack
    for part in ("`pkg/two.py`", "`git grep -q two -- pkg/two.py`", "Role: tester", "Tier: deep", "Task 2: two", "keys/server.pem"):
        assert part in pack, part
    assert "Task 1" not in pack
    change(root, "WP-1", "pkg/one.py", "one = 1\n")
    change(root, "WP-2", "pkg/two.py", "two = 2\n")
    assert lg.merge(root, "DEV-940", gate=passing)["merged"] == ["WP-1", "WP-2"]
    assert (root / "keys/server.pem").is_file()  # left out of the lanes, not deleted by them


# ---- queue column ----------------------------------------------------------------------------------

def second_story(root, path="pkg/two.py", dependency="None recorded."):
    text = HEAD.replace("DEV-940", "DEV-941").split("- [ ] **Task 1**")[0]
    (root / "docs/specs/spec-DEV-941-other.md").write_text(
        text + f"- [ ] **Task 1**: x, in `{path}` and `docs/Master-Plan.md`\n\n## 4. Dependencies\n\n- {dependency}\n", encoding="utf-8")


def test_the_queue_column_is_filled_and_read(root, capsys):
    # DEV-340 AC-9
    second_story(root)
    plan = root / "docs/Master-Plan.md"
    with plan.open("a", encoding="utf-8") as handle:
        handle.write("| 2 | DEV-941 | Other | — | [spec](specs/spec-DEV-941-other.md) |\n")
    assert run(root, "graph", "build") == 0
    ps.sync(root)
    text = plan.read_text(encoding="utf-8")
    assert "spec-DEV-940-sample.md) | safe |" in text and "spec-DEV-941-other.md) | n/a |" in text
    assert ps.refresh_parallel(root) is False
    assert nr.load_stories(root)["DEV-940"].parallel == "safe"
    rewrite(root, "| WP-2 | 2 | none |", "| WP-2 | 2 | WP-1 |")
    assert ps.refresh_parallel(root) and "| serial: each package waits for another |" in plan.read_text(encoding="utf-8")
    (root / ".agtoosa/graph.db").rename(root / "graph.bak")
    assert ps.refresh_parallel(root) is False
    capsys.readouterr()
    assert run(root, "next", "pick") == 0
    assert "parallel: serial: each package waits" in capsys.readouterr().out
    assert ship._drop_queue_rows(text, "DEV-940") == ("\n".join(ln for ln in text.splitlines() if "| DEV-940 |" not in ln) + "\n", True)


def test_a_plan_without_the_column_is_left_alone(root):
    # DEV-340 AC-9
    plan = root / "docs/Master-Plan.md"
    old = PLAN.replace(" Parallel |", "").replace("|---|---|---|---|---|---|", "|---|---|---|---|---|")
    plan.write_text(old, encoding="utf-8")
    ps.sync(root)
    assert plan.read_text(encoding="utf-8") == old
    story = nr.load_stories(root)["DEV-940"]
    assert story.queue_rank == 1 and story.parallel == ""


@pytest.mark.parametrize("path,dependency,together", [
    ("web/app.py", "None recorded.", ["DEV-940", "DEV-941"]),
    ("pkg/two.py", "None recorded.", []),
    ("web/app.py", "DEV-940", []),
])
def test_pick_names_stories_that_can_run_together(root, capsys, path, dependency, together):
    # DEV-340 AC-9
    second_story(root, path, dependency)
    assert run(root, "graph", "build") == 0
    capsys.readouterr()
    assert run(root, "next", "pick", "--json") == 0
    assert json.loads(capsys.readouterr().out)["together"] == together
    assert nr.run_together(root, nr.load_stories(root), None) == []


# ---- Kiro ------------------------------------------------------------------------------------------

def test_kiro_tasks_keep_their_dependencies(root):
    # DEV-340 AC-10
    text = ("# Implementation Plan\n\n- [x] 1. Set up\n- [ ] 2. Build\n  - [ ] 2.1 Parser\n    - _Depends: 1_\n"
            "  - [ ] 2.2 Writer\n    - _Depends: 1, 2.1_\n- [ ] 3. Ship\n  - _Depends: 2.2_\n")
    files = {".kiro/specs/x/requirements.md": "**User Story:** X\n\n1. works\n", ".kiro/specs/x/tasks.md": text}
    first = ix.parse(files, "kiro")
    assert [t.get("depends") for t in first["tasks"]] == [None, None, ["1"], ["1", "2.1"], ["2.2"]]
    again = ix.export(first, "kiro")[".kiro/specs/x/tasks.md"]
    assert again == text
    story = ix.manifest_from_spec(root, "DEV-940")
    assert [t.get("depends") for t in story["tasks"]] == [None, None, ["1", "2"]]
    assert "task_dependencies" not in ix.loss_report(story, "kiro", ix.parse(ix.export(story, "kiro"), "kiro"))["lost"]
    assert "task_dependencies" in ix.loss_report(story, "speckit", ix.parse(ix.export(story, "speckit"), "speckit"))["lost"]


# ---- planning --------------------------------------------------------------------------------------

def test_approval_checks_the_table(root, capsys):
    # DEV-340 AC-11
    rewrite(root, "Build-ready", "Planned")
    assert not [p for p in sq.must_fix(root, "DEV-940") if "work packages" in p]
    rewrite(root, "`pkg/two.py` |", "`pkg/one.py` |")
    assert any("both own pkg/one.py" in p for p in sq.must_fix(root, "DEV-940"))
    assert run(root, "spec", "approve", "DEV-940") != 0
    assert "both own pkg/one.py" in capsys.readouterr().out
    (root / SPEC).write_text(HEAD.replace("Build-ready", "Planned"), encoding="utf-8")
    assert run(root, "spec", "approve", "DEV-940") == 0


def test_the_planning_and_build_skills_explain_the_table_and_the_lanes():
    # DEV-340 AC-11
    from agtoosa.workflow import workflow_skills as ws
    body = {w.name: w.body for w in ws.WORKFLOWS}
    assert "## Work Packages" in body["ag-plan"] and "plan check-parallel" in body["ag-plan"]
    assert "lane create" in body["ag-build"] and "lane merge" in body["ag-build"]
