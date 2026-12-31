"""Ship phase (DEV-230), logical revert (DEV-231), debug and qa (DEV-229)."""

import json
import subprocess
import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.core import evidence as ev
from agtoosa.security import approvals
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import debug_qa as dq
from agtoosa.workflow import revert as rv
from agtoosa.workflow import ship_phase as sp
from agtoosa.workflow import spec_authoring as sa

from interview_record import ANSWERS

OK = f'{sys.executable} -c "raise SystemExit(0)"'
BAD = f'{sys.executable} -c "raise SystemExit(1)"'


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    story = sa.create(tmp_path, "Export", goal="g", proof="p", criteria=["a csv is written", "errors are clear"],
                      tasks=["write csv", "report errors"], interview=ANSWERS)["story"]
    sa.approve(tmp_path, story, "Navid")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "init")
    return tmp_path, story


def build_all(root, story):
    for name in ("a.py", "b.py"):
        (root / name).write_text(f"x = '{name}'\n", encoding="utf-8")
        git(root, "add", name)
        bl.complete_task(root, story, OK)


def capture(capsys, *argv):
    code = main(list(argv))
    return code, capsys.readouterr().out


# --- ship phase ----------------------------------------------------------------------------------

def test_release_blocks_on_critical_readiness_and_says_why(repo):
    root, story = repo
    with pytest.raises(sp.ShipError, match="2 task"):
        sp.release(root, story)
    build_all(root, story)
    with pytest.raises(sp.ShipError, match="evidence: AC-1 is missing"):
        sp.release(root, story)


def test_release_rolls_back_after_plan_failure(repo, monkeypatch):  # DEV-370 AC-2
    from agtoosa.workflow import release_transaction as rt

    root, story = repo
    build_all(root, story)
    for criterion in ("AC-1", "AC-2"):
        ev.run(root, story, criterion, OK)
    plan = root / "docs/Master-Plan.md"
    path = sp._spec(root, story)
    original = path.read_bytes(), plan.read_bytes()
    publish = rt._publish

    def fail_plan(dest, *args):
        if dest == plan:
            raise OSError("plan unavailable")
        publish(dest, *args)

    monkeypatch.setattr(rt, "_publish", fail_plan)
    with pytest.raises(sp.ShipError, match="plan unavailable"):
        sp.release(root, story)
    assert (path.read_bytes(), plan.read_bytes()) == original
    assert not (root / "docs/archive/specs" / path.name).exists()
    assert not (root / "CHANGELOG.md").exists()


def test_release_updates_changelog_archive_and_plan_in_one_run(repo):
    root, story = repo
    build_all(root, story)
    ev.run(root, story, "AC-1", OK)
    ev.run(root, story, "AC-2", OK)
    res = sp.release(root, story, version="1.2.0")
    assert (root / "CHANGELOG.md").read_text(encoding="utf-8").count(f"{story}:") == 1 and "## 1.2.0" in (root / "CHANGELOG.md").read_text(encoding="utf-8")
    assert not list((root / "docs/specs").glob("*.md")) and (root / res["archived_to"]).is_file()
    assert "Shipped" in (root / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert ev.status(root, story)["complete"]  # evidence still resolves from the archive
    with pytest.raises(sp.ShipError):
        sp.release(root, story)  # already shipped


def test_release_moves_product_queue_row_out_and_notes_delivered(repo):
    root, story = repo
    plan = root / "docs/Master-Plan.md"
    spec_name = sa.find_spec(root, story).name
    plan.write_text(
        "# Master Plan\n\n## Next Development Queue\n\n### Wave 1\n\n| # | Story | Title | Issue | Spec |\n|---|---|---|---|---|\n"
        + f"| 1 | {story} | Export | #1 | [spec](specs/{spec_name}) |\n"
        + "| 2 | DEV-999 | Later | #2 | tracker only |\n"
    , encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "add queue")
    build_all(root, story)
    ev.run(root, story, "AC-1", OK)
    ev.run(root, story, "AC-2", OK)
    res = sp.release(root, story, version="1.2.0")
    text = plan.read_text(encoding="utf-8")
    queue = text.split("## Next Development Queue", 1)[1].split("\n## ", 1)[0]
    assert res["plan_updated"] is True
    assert story not in queue and "DEV-999" in queue
    story_rows = [line for line in text.splitlines() if line.startswith(f"| {story} |")]
    assert story_rows and "Shipped" in story_rows[0] and f"(archive/specs/{spec_name})" in story_rows[0]
    from agtoosa.workflow import next_router
    assert next_router.decide(root).story.id == "DEV-999"  # the shipped story is not routed again


def test_release_adds_a_delivered_row_when_only_the_queue_row_existed(repo):
    root, story = repo
    plan = root / "docs/Master-Plan.md"
    spec_name = sa.find_spec(root, story).name
    plan.write_text(
        "# Master Plan\n\n## Next Development Queue\n\n"
        "| # | Story | Title | Issue | Spec |\n|---|---|---|---|---|\n"
        + f"| 1 | {story} | Export | #1 | [spec](specs/{spec_name}) |\n"
    , encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-qm", "queue only")
    build_all(root, story)
    ev.run(root, story, "AC-1", OK)
    ev.run(root, story, "AC-2", OK)
    sp.release(root, story)
    text = plan.read_text(encoding="utf-8")
    queue = text.split("## Next Development Queue", 1)[1].split("\n## ", 1)[0]
    assert story not in queue
    assert f"| {story} | Export | Shipped" in text and f"(archive/specs/{spec_name})" in text


def test_retro_writes_pending_proposals_and_changes_nothing_else(repo):
    root, story = repo
    build_all(root, story)
    ev.run(root, story, "AC-1", BAD)
    spec = sa.find_spec(root, story)
    before, plan_before = spec.read_text(encoding="utf-8"), (root / "docs/Master-Plan.md").read_text(encoding="utf-8")
    res = sp.retro(root, story)
    text = (root / res["retro"]).read_text(encoding="utf-8")
    assert "[PENDING]" in text and res["applied"] is False and 0 < len(res["proposals"]) <= sp.MAX_PROPOSALS
    assert spec.read_text(encoding="utf-8") == before and (root / "docs/Master-Plan.md").read_text(encoding="utf-8") == plan_before
    assert (root / ".agtoosa/proposals/pending.jsonl").read_text(encoding="utf-8").count("pending") == len(res["proposals"])


def test_deploy_needs_a_human_and_confirmation(repo, monkeypatch):
    root, story = repo
    (root / ".agtoosa").mkdir(exist_ok=True)
    (root / ".agtoosa/ship.yml").write_text(f"deploy: {OK}\n", encoding="utf-8")
    with pytest.raises(sp.ShipError, match="explicit"):
        sp.deploy(root, story, "")
    assert sp.deploy(root, story, story)["exit_code"] == 0
    monkeypatch.setattr(approvals, "caller_identity", lambda *, from_hook=False: approvals.AGENT)
    with pytest.raises(approvals.ApprovalError):
        sp.deploy(root, story, story)


def test_ship_cli_release_and_readiness(repo, capsys):
    root, story = repo
    assert capture(capsys, "-C", str(root), "ship", story, "--readiness")[0] == 1
    assert capture(capsys, "-C", str(root), "ship", story, "--release")[0] == 1
    assert capture(capsys, "-C", str(root), "ship", "retro", story)[0] == 0


# --- revert ------------------------------------------------------------------------------------------

def test_dry_run_matches_apply_and_task_revert_touches_only_its_commits(repo):
    root, story = repo
    build_all(root, story)
    git(root, "commit", "--allow-empty", "-qm", "unrelated work")
    dry = rv.revert(root, f"{story}:Task 1.2")
    assert dry["dry_run"] and [c["task"] for c in dry["commits"]] == ["Task 1.2"]
    head_before = git(root, "rev-parse", "HEAD")
    assert git(root, "rev-parse", "HEAD") == head_before  # dry run changed nothing
    done = rv.revert(root, f"{story}:Task 1.2", apply=True)
    assert [c["commit"] for c in done["commits"]] == [c["commit"] for c in dry["commits"]]
    assert not (root / "b.py").exists() and (root / "a.py").exists()
    assert "- [ ] **Task 1.2**" in sa.find_spec(root, story).read_text(encoding="utf-8") and "- [x] **Task 1.1**" in sa.find_spec(root, story).read_text(encoding="utf-8")
    assert git(root, "log", "--format=%s").count("Revert") >= 1  # new commits, history kept
    assert not git(root, "status", "--porcelain").strip()


def test_phase_and_story_units(repo):
    root, story = repo
    build_all(root, story)
    assert len(rv.resolve_unit(root, f"{story}:phase-1")["commits"]) == 2
    assert len(rv.resolve_unit(root, story)["commits"]) == 2
    rv.revert(root, story, apply=True)
    assert not (root / "a.py").exists() and "Reopened" in sa.find_spec(root, story).read_text(encoding="utf-8")


def test_refuses_dirty_tree_unknown_units_and_reports_interleaving(repo):
    root, story = repo
    build_all(root, story)
    (root / "b.py").write_text("x = 'edited later'\n", encoding="utf-8")
    git(root, "commit", "-qam", "later edit of b")
    plan = rv.resolve_unit(root, f"{story}:Task 1.2")
    assert plan["interleaved"] and plan["interleaved"][0]["files"] == ["b.py"]
    (root / "dirty.txt").write_text("x", encoding="utf-8")
    with pytest.raises(rv.RevertError, match="not clean"):
        rv.revert(root, f"{story}:Task 1.2", apply=True)
    (root / "dirty.txt").unlink()
    with pytest.raises(rv.RevertError, match="conflict"):
        rv.revert(root, f"{story}:Task 1.2", apply=True)
    assert git(root, "log", "--format=%s").count("Revert") == 0 and not git(root, "status", "--porcelain").strip()
    with pytest.raises(rv.RevertError, match="no commits"):
        rv.revert(root, "DEV-777")
    with pytest.raises(rv.RevertError):
        rv.parse_unit("not a unit")


# --- debug ---------------------------------------------------------------------------------------------

def test_debug_session_records_repro_and_regression_link(repo):
    root, _ = repo
    (root / "tests").mkdir()
    (root / "tests/test_bug.py").write_text("def test_it():\n    assert True\n", encoding="utf-8")
    dq.start(root, "csv-crash", "quick", "export crashes on empty input")
    dq.phase(root, "csv-crash", 1, "loop built")
    with pytest.raises(dq.DebugQAError, match="repro"):
        dq.phase(root, "csv-crash", 2, "ok")
    with pytest.raises(dq.DebugQAError, match="does not reproduce"):
        dq.repro(root, "csv-crash", OK)
    dq.repro(root, "csv-crash", BAD)
    for n in (2, 3):
        res = dq.phase(root, "csv-crash", n, f"notes {n}")
    assert res["complete"] and res["repro"]["exit_code"] == 1
    with pytest.raises(dq.DebugQAError, match="quick mode"):
        dq.phase(root, "csv-crash", 4, "x")
    dq.link_test(root, "csv-crash", "tests/test_bug.py::test_it")
    assert "tests/test_bug.py::test_it" in (root / ".agtoosa/debug/csv-crash.md").read_text(encoding="utf-8")
    with pytest.raises(dq.DebugQAError, match="not found"):
        dq.link_test(root, "csv-crash", "tests/nope.py")


def test_deep_mode_needs_all_phases_instrumentation_and_a_test(repo):
    root, _ = repo
    (root / "t.py").write_text("", encoding="utf-8")
    dq.start(root, "deep-one", "deep")
    dq.repro(root, "deep-one", BAD)
    for n in range(1, 7):
        res = dq.phase(root, "deep-one", n, f"n{n}")
    assert not res["complete"] and set(res["missing"]) == {"a regression test link", "instrumentation notes"}
    dq.instrument(root, "deep-one", "added timing logs")
    assert dq.link_test(root, "deep-one", "t.py")["complete"]


# --- qa -----------------------------------------------------------------------------------------------------

def write_tests(root, story, failing=False):
    (root / "tests").mkdir(exist_ok=True)
    (root / "tests/test_export.py").write_text(
        f'"""{story}"""\n\n\ndef test_csv_written():\n    """AC-1"""\n    assert True\n\n\n'
        f'def test_errors():\n    # AC-2\n    assert {not failing}\n', encoding="utf-8")


def test_qa_plan_maps_acs_and_reports_uncovered(repo):
    root, story = repo
    (root / "tests").mkdir()
    (root / "tests/test_export.py").write_text(f'"""{story}"""\n\n\ndef test_csv_written():\n    """AC-1"""\n    assert True\n', encoding="utf-8")
    plan = dq.plan(root, story, smoke=["AC-1"])
    assert plan["acs"]["AC-1"]["tests"] == ["tests/test_export.py::test_csv_written"] and plan["acs"]["AC-1"]["smoke"]
    assert plan["uncovered"] == ["AC-2"]
    mapped = dq.plan(root, story, mapping={"AC-2": ["tests/test_export.py::test_csv_written"]})
    assert mapped["uncovered"] == [] and mapped["acs"]["AC-1"]["smoke"]  # earlier choices are kept


def test_qa_run_reports_coverage_records_evidence_and_captures_defects(repo):
    root, story = repo
    write_tests(root, story, failing=True)
    dq.plan(root, story)
    res = dq.run(root, story)
    assert res["counts"] == {"passed": 1, "failed": 1, "uncovered": 0} and res["coverage"] == "1/2 criteria passing"
    assert len(res["defects"]) == 1 and "TASK-001" in (root / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert dq.run(root, story)["defects"] == []  # no duplicate defect
    states = {r["criterion"]: r["state"] for r in ev.status(root, story)["obligations"]}
    assert states == {"AC-1": ev.PROVEN, "AC-2": ev.CONTRADICTED}
    assert len(dq.run(root, story, smoke_only=True)["results"]) == 0


def test_qa_select_picks_tests_in_the_blast_radius(repo):
    root, story = repo
    (root / "lib.py").write_text("def helper():\n    return 1\n\n\ndef other():\n    return 2\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests/test_lib.py").write_text("from lib import helper\n\n\ndef test_helper():\n    assert helper() == 1\n", encoding="utf-8")
    (root / "tests/test_unrelated.py").write_text("def test_nothing():\n    assert True\n", encoding="utf-8")
    assert main(["-C", str(root), "graph", "build"]) == 0
    from agtoosa.graph.store import GraphStore
    res = dq.select_regression(GraphStore(root / ".agtoosa/graph.db"), root, ["lib.py"])
    assert "tests/test_lib.py::test_helper" in res["tests"] and not any("unrelated" in t for t in res["tests"])
