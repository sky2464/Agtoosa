"""Verified-action contracts (DEV-273 AC-5): no fabricated evidence, no unlabelled causality."""

import pytest

from agtoosa.workflow import verified_actions as va


def _act():
    return va.propose_action("repair", "pkg.mod", "decouple cycle", "python -m pytest -q")


def test_proposal_has_no_evidence_and_is_not_verified():
    a = _act()
    assert a.status == va.PROPOSED and a.evidence == []


def test_only_a_real_zero_exit_verifies():
    assert va.verify_action(_act(), lambda c: (0, "ok")).status == va.VERIFIED
    failed = va.verify_action(_act(), lambda c: (1, "boom"))
    assert failed.status == va.FAILED and failed.evidence[0].exit_code == 1


def test_forged_or_mismatched_evidence_never_verifies():
    a = _act()
    va.attach_external_evidence(a, "something else", 0, "abc")
    va.attach_external_evidence(a, a.check_command, 0, "")
    va.attach_external_evidence(a, a.check_command, "0", "abc")  # type: ignore[arg-type]
    assert a.status == va.PROPOSED and a.evidence == []


def test_check_command_required():
    with pytest.raises(ValueError):
        va.propose_action("check", "x", "s", "  ")


def test_static_relationship_is_not_causal():
    assert va.label_relationship({"source_id": "a", "target_id": "b", "edge_type": "calls", "provenance": "ast"})["causal_claim"] is False
    assert va.label_relationship({"source_id": "a", "target_id": "b", "edge_type": "calls"})["label"] == "static_relationship"
    assert va.label_relationship({"source_id": "a", "target_id": "b", "edge_type": "calls", "provenance": "interventional"})["causal_claim"] is True
