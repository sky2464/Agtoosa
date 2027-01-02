"""Spec authoring flow (DEV-227)."""

import json
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import spec_authoring as sa
from agtoosa.core.model import NodeType
from agtoosa.parser.doc_parser import MarkdownDocParser

from interview_record import INTERVIEW, record_answers


def make(root, title="Add export", **kw):
    args = dict(goal="Users can export", proof="file appears", criteria=["a CSV is written"], tasks=["write CSV"], **INTERVIEW)
    args.update(kw)
    return sa.create(root, title, **args)


def parsed(root, res):
    nodes, _ = MarkdownDocParser().parse(root / res["path"], root)
    return {t: [n for n in nodes if n.node_type == t] for t in (NodeType.STORY, NodeType.CRITERION, NodeType.TASK)}


def test_new_spec_parses_back_into_story_criteria_and_tasks(tmp_path):
    res = make(tmp_path, criteria=["one", "two"])
    nodes = parsed(tmp_path, res)
    assert nodes[NodeType.STORY][0].metadata["story_id"] == res["story"] == "DEV-001"
    assert (len(nodes[NodeType.CRITERION]), len(nodes[NodeType.TASK])) == (2, 1)
    assert res["story"] in (tmp_path / "docs/Master-Plan.md").read_text(encoding="utf-8")


def test_ids_never_collide_with_specs_or_master_plan(tmp_path):
    (tmp_path / "docs/specs").mkdir(parents=True)
    (tmp_path / "docs/specs/spec-DEV-040-old.md").write_text("# DEV-040: Old\n", encoding="utf-8")
    (tmp_path / "docs/Master-Plan.md").write_text("# Plan\n\nqueued DEV-255\n\n## Later\ntext\n", encoding="utf-8")
    a, b = make(tmp_path, "First"), make(tmp_path, "Second")
    assert (a["story"], b["story"]) == ("DEV-256", "DEV-257")
    plan = (tmp_path / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert "## Later\ntext" in plan and plan.index("DEV-256 |") < plan.index("DEV-257 |")


def _git(root, *args):
    import subprocess
    subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)


def test_next_id_skips_an_id_held_only_by_a_branch(tmp_path):
    # DEV-354 AC-1, DEV-358 AC-1
    _git(tmp_path, "init", "-q", "-b", "main")
    _git(tmp_path, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "init")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "Master-Plan.md").write_text("| DEV-007 | done |\n", encoding="utf-8")
    _git(tmp_path, "branch", "fix/dev-012-draft")
    assert sa.next_id(tmp_path) == "DEV-013"
    _git(tmp_path, "update-ref", "refs/remotes/origin/feat/DEV-017-only", "HEAD")
    assert sa.next_id(tmp_path) == "DEV-018"


def test_next_id_works_outside_a_git_repo(tmp_path, monkeypatch):
    # DEV-354 AC-1, DEV-358 AC-1
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "Master-Plan.md").write_text("| DEV-007 | done |\n", encoding="utf-8")
    assert sa.next_id(tmp_path) == "DEV-008"


def test_archived_and_declared_ids_not_prose(tmp_path, monkeypatch):
    # DEV-358 AC-1
    monkeypatch.setenv("PATH", "")
    archive = tmp_path / "docs/archive/specs"
    archive.mkdir(parents=True)
    (archive / "spec-DEV-041-old.md").write_text("# DEV-041: Old\nExample: DEV-987\n", encoding="utf-8")
    plan = tmp_path / "docs/Master-Plan.md"
    plan.write_text("| 1 | DEV-038 | See DEV-999 |\nExample: DEV-888\n", encoding="utf-8")
    assert make(tmp_path, "New slug")["story"] == "DEV-042"
    (archive / "legacy.md").write_text("# DEV-050: Archived\n", encoding="utf-8")
    assert sa.next_id(tmp_path) == "DEV-051"
    plan.write_text("| 2 | **DEV-060** | Example DEV-999 |\n", encoding="utf-8")
    assert sa.next_id(tmp_path) == "DEV-061"


@pytest.mark.parametrize("title", ["Original", "Different slug"])
def test_collision_after_allocation_preserves_spec_and_plan(tmp_path, monkeypatch, title):
    # DEV-358 AC-1
    allocate = sa.next_id

    def competing_writer(root):
        candidate = allocate(root)
        folder = root / "docs/specs"
        folder.mkdir(parents=True)
        (folder / "spec-DEV-001-original.md").write_text("original", encoding="utf-8")
        return candidate

    monkeypatch.setattr(sa, "next_id", competing_writer)
    with pytest.raises(sa.SpecError, match="already allocated"):
        make(tmp_path, title)
    assert [p.read_text(encoding="utf-8") for p in (tmp_path / "docs/specs").iterdir()] == ["original"]
    assert not (tmp_path / "docs/Master-Plan.md").exists()


def test_input_cannot_inject_structure(tmp_path):
    res = make(tmp_path, "T\n## Approval", criteria=["x\n- **AC-9**: sneaky"])
    assert len(parsed(tmp_path, res)[NodeType.CRITERION]) == 1
    assert "\n## Approval" not in (tmp_path / res["path"]).read_text(encoding="utf-8")


def test_approval_is_refused_while_gaps_remain(tmp_path):
    res = sa.create(tmp_path, "Vague")
    with pytest.raises(sa.SpecError, match="placeholder"):
        sa.approve(tmp_path, res["story"], "me")
    assert "Planned" in (tmp_path / res["path"]).read_text(encoding="utf-8")


def test_approve_then_amend_is_recorded_and_needs_reapproval(tmp_path):
    res = make(tmp_path)
    out = sa.approve(tmp_path, res["story"], "navid")
    text = (tmp_path / res["path"]).read_text(encoding="utf-8")
    assert "**Status:** Build-ready" in text and f"approved by navid (spec {out['digest']})" in text
    with pytest.raises(sa.SpecError, match="already approved"):
        sa.approve(tmp_path, res["story"], "navid")
    assert sa.amend(tmp_path, res["story"], "add a column")["needs_reapproval"]
    assert sa.amend(tmp_path, res["story"], "rename it")["needs_reapproval"] is False
    text = (tmp_path / res["path"]).read_text(encoding="utf-8")
    assert text.count("## Amendments") == 1 and "add a column (after approval" in text and "rename it" in text
    sa.approve(tmp_path, res["story"], "navid")
    assert (tmp_path / res["path"]).read_text(encoding="utf-8").count("approved by navid") == 2


def test_approve_leaves_queue_row_columns_unchanged(tmp_path):
    res = make(tmp_path)
    plan = tmp_path / "docs/Master-Plan.md"
    before = plan.read_text(encoding="utf-8")
    row = next(line for line in before.splitlines() if res["story"] in line)
    assert "| # | Story | Title | Issue | Spec |" in before and "## Stories" not in before
    assert res["story"] in row and "specs/spec-" in row
    out = sa.approve(tmp_path, res["story"], "navid")
    assert out["plan_updated"] is False
    assert plan.read_text(encoding="utf-8") == before
    assert "**Status:** Build-ready" in (tmp_path / res["path"]).read_text(encoding="utf-8")


def test_reapproval_and_amend_leave_queue_rows_unchanged(tmp_path):
    res = make(tmp_path)
    plan = tmp_path / "docs/Master-Plan.md"
    before = plan.read_text(encoding="utf-8")
    sa.approve(tmp_path, res["story"], "navid")
    sa.amend(tmp_path, res["story"], "adjust wording")
    out = sa.approve(tmp_path, res["story"], "navid")
    assert out["plan_updated"] is False and plan.read_text(encoding="utf-8") == before


def test_refresh_preserves_known_parallel_decisions_without_the_linked_spec(tmp_path):
    from agtoosa.workflow import plan_sync

    plan = tmp_path / "docs/Master-Plan.md"
    plan.parent.mkdir()
    text = ("## Next Development Queue\n\n| # | Story | Title | Issue | Spec | Parallel |\n"
            "|---|---|---|---|---|---|\n| 1 | DEV-123 | Other | - | missing | serial: shared tests |\n")
    plan.write_text(text, encoding="utf-8")
    assert not plan_sync.refresh_parallel(tmp_path)
    assert plan.read_text(encoding="utf-8") == text


def test_queue_copy_real_master_plan_new_approve_and_quality_commands(tmp_path, capsys):
    root = ["-C", str(tmp_path)]
    (tmp_path / "docs").mkdir()
    source_plan = Path(__file__).resolve().parent.parent / "docs" / "Master-Plan.md"
    source_text = source_plan.read_text(encoding="utf-8")
    (tmp_path / "docs" / "Master-Plan.md").write_text(source_text, encoding="utf-8")
    stories_before = source_text.count("## Stories")
    assert main(root + ["spec", "new", "Queue fixture story", "--goal", "Queue row exists", "--proof", "row check passes",
                        "--criterion", "The row returns the spec filename in the Spec cell", "--task", "Write queue row", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    sid = payload["story"]
    plan = (tmp_path / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
    row = next(line for line in plan.splitlines() if sid in line and "specs/" in line)
    assert Path(payload["path"]).name in row and plan.count("## Stories") == stories_before
    for action in ("clarify", "checklist", "analyze"):
        assert main(root + ["spec", action, sid, "--json"]) == 0
        capsys.readouterr()
    record_answers(tmp_path, sid)
    assert main(root + ["spec", "approve", sid, "--by", "Navid", "--json"]) == 0
    capsys.readouterr()
    assert (tmp_path / "docs" / "Master-Plan.md").read_text(encoding="utf-8") == plan
    assert "**Status:** Build-ready" in (tmp_path / payload["path"]).read_text(encoding="utf-8")


def test_quick_spec_is_approvable_as_is(tmp_path):
    res = sa.create(tmp_path, "Fix typo", quick=True)
    assert sa.quality_problems(tmp_path, res["story"]) == []


def test_bad_ids_are_rejected(tmp_path):
    for bad in ("../x", "DEV-*", ""):
        with pytest.raises(sa.SpecError):
            sa.approve(tmp_path, bad, "me")


def test_cli_flow_and_existing_query_still_work(tmp_path, capsys):
    root = ["-C", str(tmp_path)]
    assert main(root + ["spec", "new", "Add", "export", "--goal", "g", "--proof", "p",
                        "--criterion", "c", "--task", "t", "--json"]) == 0
    sid = json.loads(capsys.readouterr().out)["story"]
    record_answers(tmp_path, sid)
    assert main(root + ["spec", "approve", sid, "--by", "me", "--json"]) == 0
    assert main(root + ["spec", "amend", sid, "--note", "n", "--json"]) == 0
    assert main(root + ["spec", "approve", "DEV-999", "--by", "me"]) == 1
    capsys.readouterr()
    assert main(root + ["spec", sid, "--json"]) == 0
    assert sid in capsys.readouterr().out
    assert main(root + ["spec", sid, "extra"]) == 2


def test_cli_approve_without_by_uses_default_approver_and_does_not_prompt(tmp_path, capsys):
    root = ["-C", str(tmp_path)]
    assert main(root + ["spec", "new", "Add", "export", "--goal", "g", "--proof", "p",
                        "--criterion", "c", "--task", "t", "--json"]) == 0
    sid = json.loads(capsys.readouterr().out)["story"]
    record_answers(tmp_path, sid)
    assert main(root + ["spec", "approve", sid, "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["story"] == sid and out["approved_by"]
    assert main(root + ["spec", "verify", sid]) == 0
    capsys.readouterr()


def test_cli_approve_with_bare_by_uses_default_approver(tmp_path, capsys):
    root = ["-C", str(tmp_path)]
    assert main(root + ["spec", "new", "Add", "export", "--goal", "g", "--proof", "p",
                        "--criterion", "c", "--task", "t", "--json"]) == 0
    sid = json.loads(capsys.readouterr().out)["story"]
    record_answers(tmp_path, sid)
    assert main(root + ["spec", "approve", sid, "--by", "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["approved_by"]
    assert main(root + ["spec", "verify", sid]) == 0


def test_spec_checklist_exit_code_counts_only_failed_must_fix_items(tmp_path, capsys):
    root = ["-C", str(tmp_path)]
    assert main(root + ["spec", "new", "Add", "export", "--goal", "g", "--proof", "p",
                        "--criterion", "export returns a CSV file", "--task", "write CSV", "--json"]) == 0
    sid = json.loads(capsys.readouterr().out)["story"]
    assert main(root + ["spec", "checklist", sid, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["blocking"] == 0
    assert all(item["pass"] for item in payload["items"] if item["severity"] == "must-fix")


def test_a_full_spec_records_the_interview_and_still_parses(tmp_path):
    # DEV-316 AC-7
    res = sa.create(tmp_path, "Export", goal="g", proof="p", criteria=["a"], tasks=["t"])
    text = (tmp_path / res["path"]).read_text(encoding="utf-8")
    assert "\n> **Interview:** decisions\n" in text
    assert text.index("## Interview") < text.index("### Found without asking") < text.index("### Asked and answered") \
        < text.index("### Assumptions") < text.index("## 1. Goal Contract")
    nodes = parsed(tmp_path, res)
    assert [len(nodes[t]) for t in (NodeType.STORY, NodeType.CRITERION, NodeType.TASK)] == [1, 1, 1]


def test_a_quick_spec_has_no_interview(tmp_path):
    # DEV-316 AC-9
    res = sa.create(tmp_path, "Fix typo", quick=True)
    assert "Interview" not in (tmp_path / res["path"]).read_text(encoding="utf-8")
    assert sa.approve(tmp_path, res["story"], "me")["story"] == res["story"]


def test_what_a_person_types_in_the_terminal_is_their_interview(tmp_path, monkeypatch, capsys):
    # DEV-316 AC-10
    typed = iter(["People can export", "A file appears", "PDF files", "admins only", "large tables", "a CSV file is written", "", "write it", ""])
    monkeypatch.setattr("builtins.input", lambda _prompt="": next(typed))
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    assert main(["-C", str(tmp_path), "spec", "new", "Export", "--no-links"]) == 0
    text = sa.find_spec(tmp_path, "DEV-001").read_text(encoding="utf-8")
    assert "- **Q1**: What will be true when it is done? — **Answer:** People can export" in text
    assert "- **Q2**: How will that be shown? — **Answer:** A file appears" in text
    assert sa.approve(tmp_path, "DEV-001", "me")["story"] == "DEV-001"
