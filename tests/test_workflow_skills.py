"""Workflows as on-demand skills (DEV-201)."""

import json
import re
import tempfile
from pathlib import Path

from agtoosa.workflow import workflow_skills as ws


def test_catalog_is_valid_and_within_budget():
    assert ws.validate() == []
    assert ws.upfront_cost() <= ws.UPFRONT_BUDGET_CHARS


def test_bodies_stay_out_of_the_upfront_cost():
    assert ws.upfront_cost() < sum(len(w.body) for w in ws.WORKFLOWS)


def test_validate_rejects_bad_skills():
    long = ws.WorkflowSkill("agtoosa-x", "d" * (ws.MAX_DESCRIPTION_CHARS + 1), "b")
    bad_name = ws.WorkflowSkill("other", "ok", "b")
    problems = ws.validate((long, bad_name, ws.WorkflowSkill("other", "ok", "b")))
    assert any("description" in p for p in problems)
    assert any("must start with" in p for p in problems)
    assert any("duplicate" in p for p in problems)


def test_every_command_in_a_body_exists_in_the_cli(capsys):
    """Run `<command> --help` for each documented command; argparse exits 2 on an unknown one."""
    from agtoosa.cli.main import main
    seen = set()
    for w in ws.WORKFLOWS:
        for span in re.findall(r"`(agtoosa [^`]+)`", w.body):
            words = []
            for word in span.split()[1:]:
                if not re.fullmatch(r"[a-z][a-z0-9-]*", word):
                    break
                words.append(word)
            # a trailing bare word may be a positional argument; try the longest valid prefix
            while words:
                try:
                    main(words + ["--help"])
                except SystemExit as exc:
                    ok = exc.code in (0, None)
                else:
                    ok = True
                if ok:
                    break
                words.pop()
            assert words, f"{w.name} references unknown command: {span}"
            seen.add(" ".join(words))
    capsys.readouterr()
    assert {"query", "review", "ship", "spec", "refactor dead-code", "wiki build"} <= seen


def test_install_writes_one_skill_per_workflow_for_each_host():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        res = ws.install_workflows(root)
        assert len(res["installed_files"]) == 3 * len(ws.WORKFLOWS)
        text = (root / ".claude/skills/agtoosa-review/SKILL.md").read_text()
        assert text.startswith("---\nname: agtoosa-review\ndescription: ")
        assert (root / ".agents/skills/agtoosa-spec/SKILL.md").exists()
        assert (root / ".opencode/skills/agtoosa-review/SKILL.md").exists()


def test_install_is_idempotent_and_keeps_user_files():
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        mine = root / ".claude/skills/agtoosa-review/SKILL.md"
        mine.parent.mkdir(parents=True)
        mine.write_text("my own skill")
        res = ws.install_workflows(root, target="claude")
        assert str(mine) in res["skipped_user_files"]
        assert mine.read_text() == "my own skill"
        first = ws.install_workflows(root, target="claude")
        second = ws.install_workflows(root, target="claude")
        assert first["installed_files"] == second["installed_files"]


def test_cli_list_and_install(capsys):
    from agtoosa.cli.main import main
    with tempfile.TemporaryDirectory() as d:
        assert main(["--workspace", d, "skill", "list", "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert len(data["skills"]) == len(ws.WORKFLOWS)
        assert main(["--workspace", d, "skill", "install", "--workflows", "-t", "agents", "--json"]) == 0
        out = json.loads(capsys.readouterr().out)
        assert len(out["installed_files"]) == len(ws.WORKFLOWS)
        assert (Path(d) / ".agents/skills/ag-handoff/SKILL.md").exists()
        assert not (Path(d) / ".claude/skills/ag-handoff/SKILL.md").exists()
        assert main(["--workspace", d, "skill", "install", "--workflows", "--json"]) == 0
        out = json.loads(capsys.readouterr().out)
        assert len(out["installed_files"]) == 3 * len(ws.WORKFLOWS)


def test_simple_flow_skills_exist_and_install(tmp_path):
    names = {w.name for w in ws.WORKFLOWS}
    assert {"ag", "ag-plan", "ag-build", "ag-ship", "ag-handoff"} <= names
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".agents/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".opencode/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".claude/skills/ag/SKILL.md").exists()
    assert (tmp_path / ".agents/skills/ag-handoff/SKILL.md").exists()
    ship = next(w for w in ws.WORKFLOWS if w.name == "ag-ship")
    assert "never run it yourself" in ship.body.lower()
    plan = next(w for w in ws.WORKFLOWS if w.name == "ag-plan")
    assert "spec approve" in plan.body and "never by you" not in plan.body
    handoff = next(w for w in ws.WORKFLOWS if w.name == "ag-handoff")
    assert "agtoosa handoff --session" in handoff.body
    assert "Never include secrets" in handoff.body


def test_plan_skills_check_quality_before_approval_and_verify_after():
    plan = next(w for w in ws.WORKFLOWS if w.name == "ag-plan")
    assert "spec clarify" in plan.body and "spec checklist" in plan.body and "spec analyze" in plan.body
    assert plan.body.index("spec analyze") < plan.body.index("spec approve") < plan.body.index("spec verify")
    internal = next(w for w in ws.WORKFLOWS if w.name == "agi-plan")
    assert internal.body.index("spec analyze") < internal.body.index("spec approve") < internal.body.index("spec verify")


def test_internal_agi_skills_force_the_engine_track_and_refuse_elsewhere(tmp_path):
    names = {w.name for w in ws.WORKFLOWS}
    assert {"agi", "agi-plan", "agi-build", "agi-ship"} <= names
    for w in ws.WORKFLOWS:
        if w.name.startswith("agi"):
            assert "agtoosa track --request engine" in w.body and "stop" in w.body
    build = next(w for w in ws.WORKFLOWS if w.name == "agi-build")
    assert "Never lower a floor" in build.body
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".claude/skills/agi-plan/SKILL.md").exists()
