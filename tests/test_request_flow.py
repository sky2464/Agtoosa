"""One request moves from intent to a verified result, and stops where a person must decide (DEV-412)."""

import subprocess
import sys

import pytest

from agtoosa.workflow import autopilot, request_flow as rf
from agtoosa.workflow import spec_authoring as sa
from interview_record import INTERVIEW

SETTLED = {name: "settled" for name, _ in rf.DECISION_ORDER}


@pytest.fixture
def project(tmp_path):
    autopilot.set_mode(tmp_path)
    (tmp_path / "greet.py").write_text("def greet():\n    return 'hi'\n", encoding="utf-8")
    (tmp_path / "test_greet.py").write_text("from greet import greet\n\ndef test_greet():\n    assert greet() == 'hello'\n", encoding="utf-8")
    return tmp_path


def test_one_small_request_reaches_a_verified_change_without_a_spec(project):
    # DEV-412 AC-1 AC-3
    request, edited, verified, reconciled, seen = "change the greeting text to hello", False, "", False, []
    for _ in range(8):
        step = rf.next_step(project, request, files=["greet.py"], edited=edited, verification=verified, reconciled=reconciled)
        seen.append(step.action)
        if step.action == "edit":
            (project / "greet.py").write_text("def greet():\n    return 'hello'\n", encoding="utf-8")
            edited = True
        elif step.action == "verify":
            done = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_greet.py"], cwd=project)
            verified = "passed" if done.returncode == 0 else "failed"
        elif step.action == "reconcile":
            reconciled = True
        else:
            break
    assert seen == ["edit", "verify", "reconcile", "done"]
    assert "return 'hello'" in (project / "greet.py").read_text(encoding="utf-8")
    assert not (project / "docs").exists()


@pytest.mark.parametrize("request_text", ["how does greeting work?", "plan a greeting redesign", "save a new greeting for later"])
def test_read_only_and_plan_only_requests_never_edit(project, request_text):
    # DEV-412 AC-1
    assert rf.next_step(project, request_text).action != "edit"


def test_formal_work_needs_the_interview_and_an_approved_story(project):
    # DEV-412 AC-2
    assert rf.next_step(project, "change the login rules").action == "interview"
    story = sa.create(project, "Login", goal="g", proof="p", criteria=["a file is written"], tasks=["t"], **INTERVIEW)["story"]
    blocked = rf.next_step(project, "change the login rules", story=story)
    assert blocked.action == "blocked" and "not build-ready" in blocked.reason
    sa.approve(project, story, "me")
    assert rf.next_step(project, "change the login rules", story=story).action == "edit"
    path = sa.find_spec(project, story)
    path.write_text(path.read_text(encoding="utf-8").replace("- **Open**:", "- **Open**: who may log in"), encoding="utf-8")
    assert "open decision" in rf.next_step(project, "change the login rules", story=story).reason


def test_failing_checks_stop_after_two_tries_and_never_publish(project):
    # DEV-412 AC-2
    again = rf.next_step(project, "change the greeting text", edited=True, verification="failed", attempts=1)
    stuck = rf.next_step(project, "change the greeting text", edited=True, verification="failed", attempts=2)
    assert again.action == "edit" and stuck.action == "blocked"


@pytest.mark.parametrize("need", ["commit", "push", "spend", "deploy", "publish"])
def test_external_effects_wait_for_a_scoped_yes(project, need):
    # DEV-412 AC-4
    step = rf.next_step(project, "add a footer", needs=[need])
    assert step.action == "authorize" and step.needs == need
    assert rf.next_step(project, "add a footer", needs=[need], authorized=[need]).action == "edit"
    assert rf.next_step(project, "release it").needs == "publish"


def test_each_turn_asks_one_question_and_uses_every_answer(project):
    # DEV-412 AC-5 AC-6 AC-7
    first = rf.next_step(project, "plan a booking system")
    assert first.action == "interview" and first.needs == "Scope" and first.question.count("?") == 1
    after = rf.interview_turn({"Scope": "bookings", "Risks": "double booking", "Constraints": "weekdays only"})
    assert after.needs == "Excluded"
    check = rf.interview_turn(SETTLED)  # DEV-412 AC-6: a clear request still gets one scope check
    assert check.needs == "Scope check" and check.question.count("?") == 1
    assert rf.interview_turn(SETTLED, confirmed=True).action == "plan"
    assert rf.interview_turn(SETTLED, asked="Scope check").action == "plan"
    assert rf.interview_turn(SETTLED, asked="Scope check", stalled=True).action == "paused"
    changed = rf.interview_turn(SETTLED, blockers=["weekend opening"])
    assert changed.action == "interview" and "weekend opening" in changed.question


def test_a_stalled_decision_pauses_once_instead_of_repeating(project):
    # DEV-412 AC-8
    turn = rf.interview_turn({}, asked="Scope", stalled=True)
    assert turn.action == "paused" and turn.question == "" and "nothing was written" in turn.reason
    assert rf.interview_turn({"Scope": "x"}, asked="Scope", stalled=True).action == "interview"


def test_manual_mode_waits_for_a_command(project):
    # DEV-412 AC-3
    autopilot.set_mode(project, "manual")
    assert rf.next_step(project, "add a footer").action == "wait"
    assert rf.next_step(project, "/ag-build").action != "wait"
    assert rf.next_step(project, "stop").action == "paused"
