"""/ag-next: run the next lifecycle phase, with its aliases."""

from agtoosa.workflow import skill_router as sk
from agtoosa.workflow import workflow_skills as ws


def test_ag_next_reviews_the_plan_and_hands_off_the_next_step():
    skill = next(w for w in ws.WORKFLOWS if w.name == "ag-next")
    assert "agtoosa track" in skill.body
    assert "agtoosa status plan" in skill.body and "agtoosa status git" in skill.body
    assert "agtoosa next dry" in skill.body and "docs/Master-Plan.md" in skill.body
    assert all(target in skill.body for target in ("/ag-plan", "/ag-build", "/ag-ship"))
    for alias in ("/Next", "Naxt", "ag-Next", "Agtoosa Next"):
        assert alias in skill.description or alias in skill.body
    assert ws.validate() == []


def test_ag_next_installs_and_routes_its_aliases(tmp_path):
    ws.install_workflows(tmp_path)
    assert (tmp_path / ".agents/skills/ag-next/SKILL.md").exists()
    assert (tmp_path / ".claude/skills/ag-next/SKILL.md").exists()
    assert (tmp_path / ".opencode/commands/ag-next.md").exists()
    for phrase in ("/ag-next", "/Next", "Naxt", "ag-Next", "Agtoosa Next", "next"):
        assert sk.route(tmp_path, phrase)["skill"] == "ag-next", phrase
    # Existing simple-flow routes stay on their own skills.
    assert sk.route(tmp_path, "what next")["skill"] == "ag"
    assert sk.route(tmp_path, "build the next task")["skill"] == "ag-build"
