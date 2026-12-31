"""Regression tests for the revision-bound delivery verdict."""

import pytest

from agtoosa.workflow.delivery_verdict import verify_delivery


@pytest.fixture
def snapshot():
    result = {"revision": "abc123", "passed": True}
    return {
        "tests": [dict(result, story="DEV-383", criterion=ac, test=name)
                  for ac, name in (("AC-1", "test_one"), ("AC-2", "test_two"))],
        "review": dict(result, reviewer="bob"),
        "architecture": result.copy(),
        "ci": result.copy(),
    }


def verdict(snapshot):
    return verify_delivery("DEV-383", "abc123", ["AC-1", "AC-2"], "alice", snapshot)


# DEV-383 AC-1
def test_complete_snapshot(snapshot):
    decision = verdict(snapshot)
    assert decision.passed and decision.reasons == ()


@pytest.mark.parametrize("field,value,reason", [
    ("story", "DEV-382", "story"), ("revision", "abc", "stale"),
    ("criterion", "AC-3", "unknown"), ("test", " ", "identifier"),
    ("passed", False, "failed"), ("passed", "true", "failed"),
])
def test_reject_invalid_test(snapshot, field, value, reason):
    snapshot["tests"][0][field] = value
    decision = verdict(snapshot)
    assert not decision.passed
    assert any(reason in r for r in decision.reasons)
    assert any("AC-1: missing" in r for r in decision.reasons)


def test_failed_duplicate_not_hidden_by_pass(snapshot):
    snapshot["tests"].insert(0, dict(snapshot["tests"][0], passed=False))
    assert not verdict(snapshot).passed


def test_no_vacuous_acceptance(snapshot):
    assert not verify_delivery("DEV-383", "abc123", [], "alice", dict(snapshot, tests=[])).passed
    snapshot["tests"][1] = None
    assert any("AC-2: missing" in r for r in verdict(snapshot).reasons)


# DEV-383 AC-2
@pytest.mark.parametrize("gate", ["review", "architecture", "ci"])
@pytest.mark.parametrize("change", [None, {"passed": 1}, {"passed": False}, {"revision": "abc"}])
def test_every_gate_required_for_exact_revision(snapshot, gate, change):
    if change is None:
        del snapshot[gate]
    else:
        snapshot[gate].update(change)
    decision = verdict(snapshot)
    assert not decision.passed
    assert any(r.startswith(gate + ":") for r in decision.reasons)


@pytest.mark.parametrize("reviewer", [" Alice ", "", None])
def test_independent_review(snapshot, reviewer):
    snapshot["review"]["reviewer"] = reviewer
    assert not verdict(snapshot).passed


def test_explain_all_blockers():
    decision = verdict({})
    assert not decision.passed
    for label in ("AC-1", "AC-2", "review", "architecture", "ci"):
        assert any(r.startswith(label + ":") for r in decision.reasons)
