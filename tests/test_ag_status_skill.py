"""ag-status: read-only Master-Plan review skill (ported from legacy AgToosa_Status.md)."""

from agtoosa.workflow import skill_router as sk
from agtoosa.workflow import workflow_skills as ws


def test_ag_status_is_a_read_only_master_plan_review_skill():
    skill = next(w for w in ws.WORKFLOWS if w.name == "ag-status")
    assert "agtoosa track" in skill.body
    assert "agtoosa status plan" in skill.body and "agtoosa status git" in skill.body
    assert "agtoosa next dry" in skill.body and "docs/Master-Plan.md" in skill.body
    assert "read-only" in skill.body.lower() and "never edit" in skill.body.lower()
    assert "Fix with:" in skill.body
    assert "AgToosa_Status.md" in skill.body and "3f0ea7a" in skill.body
    assert ws.validate() == []


def test_ag_status_installs_and_routes(tmp_path):
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".agents/skills/ag-status/SKILL.md").exists()
    assert (tmp_path / ".opencode/commands/ag-status.md").exists()
    assert sk.route(tmp_path, "review the master plan")["skill"] == "ag-status"
    assert sk.route(tmp_path, "show the plan health")["skill"] == "ag-status"
