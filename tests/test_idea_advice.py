"""Saving stays out of the build, and only confirmed prerequisites hold work back (DEV-417)."""

import json

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import autopilot, ideas, plan_advice as pa, request_flow as rf

DEPS = {"payments": ["booking"], "booking": ["schedule"]}


def test_save_only_creates_an_idea_and_never_edits(tmp_path, capsys):
    # DEV-417 AC-1 AC-3
    autopilot.set_mode(tmp_path)
    assert main(["-C", str(tmp_path), "next", "step", "save payments for later", "--json"]) == 0
    step = json.loads(capsys.readouterr().out)
    assert step["action"] == "done" and "IDEA-" in step["reason"] and len(ideas.listing(tmp_path)) == 1
    assert rf.save_idea(tmp_path, "what about payments?").action == "answer" and len(ideas.listing(tmp_path)) == 1


def test_a_real_prerequisite_is_explained_and_independent_work_is_not_held(tmp_path):
    # DEV-417 AC-3
    step = rf.prerequisite_step("payments", DEPS)
    assert step.needs == "schedule" and step.reason == "payments needs schedule, then booking first"
    assert rf.prerequisite_step("dark mode", DEPS).action == "edit"
    assert rf.prerequisite_step("payments", DEPS, done=["schedule", "booking"]).action == "edit"


def test_guesses_never_block_and_conflicts_ask(tmp_path):
    # DEV-417 AC-4
    found = pa.next_unblocked("styling", {}, suggested={"styling": ["design system"]})
    assert not found["blocked"] and "not confirmed" in found["suggestions"][0]
    loop = rf.prerequisite_step("a", {"a": ["b"], "b": ["a"]})
    assert loop.action == "ask" and "wait on each other" in loop.question
    tie = rf.prerequisite_step("a", {}, priorities={"a": 1, "b": 1})
    assert tie.action == "ask" and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("priorities", [{"search": 1}, {"search": 1, "export": 2}])
def test_a_priority_change_keeps_the_old_recommendation_and_adds_no_edge(priorities):
    # DEV-417 AC-5
    confirmed = {"export": ["booking"]}
    found = pa.next_unblocked("search", confirmed, priorities=priorities, previous="export")
    assert found["next"] == "search" and found["previous"] == "export" and confirmed == {"export": ["booking"]}
