"""`/ag next`: review the plan and do the next step. It replaced /ag-next, whose old names still lead to /ag."""

from agtoosa.workflow import skill_router as sk
from agtoosa.workflow import workflow_skills as ws


def test_ag_next_reviews_the_plan_and_hands_off_the_next_step():
    # DEV-349 AC-9
    body = next(w for w in ws.WORKFLOWS if w.name == "ag").body
    step = body[body.index("## The next step"):body.index("## A request")]
    assert step.startswith("## The next step: `/ag` or `/ag next`")
    assert "agtoosa next dry" in step and "agtoosa status plan" in step and "agtoosa status git" in step
    assert all(target in step for target in ("/ag-plan", "/ag-build", "/ag-ship"))
    assert "Nothing open" in step and "from the graph" in step


def test_other_words_after_ag_are_a_request():
    # DEV-349 AC-9
    body = next(w for w in ws.WORKFLOWS if w.name == "ag").body
    assert "No words, or only the word `next`: do the next step." in body
    assert "Anything else is a request, even when it starts with \"next\"" in body


def test_the_old_names_route_to_ag(tmp_path):
    # DEV-349 AC-5
    ws.install_workflows(tmp_path)
    for phrase in ("/ag next", "/ag-next", "/Next", "Naxt", "ag-Next", "Agtoosa Next", "next", "what next"):
        assert sk.route(tmp_path, phrase)["skill"] == "ag", phrase
    assert sk.route(tmp_path, "build the next task")["skill"] == "ag-build"
