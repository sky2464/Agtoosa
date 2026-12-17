"""DEV-068/069: cited investigation, uncertainty and the capability ledger."""

import json

from agtoosa.cli import main as cli_main
from agtoosa.workflow import capability_ledger as cl
from agtoosa.workflow import investigation as inv

SNAP = {"id": "snap-1"}


def H(i, name, t="function", path="a.py", line=3):
    return {"id": i, "name": name, "node_type": t, "path": path, "start_line": line}


def test_no_evidence_is_unknown_not_invented():
    a = inv.build_answer("why does zebra exist", [], {}, SNAP, [])
    assert a.status == "unknown" and not a.citations and a.missing_evidence


def test_grounded_answer_cites_snapshot():
    a = inv.build_answer("where is parse", [H("func:a.py:parse", "parse")], {}, SNAP, [])
    assert a.status == "grounded" and a.fresh
    assert a.citations[0].render() == "a.py:3 [func:a.py:parse @ snap-1]"


def test_ambiguity_and_unexamined_files_surface_uncertainty():
    hits = [H("func:a.py:validate", "validate"), H("func:b.py:validate", "validate", path="b.py")]
    a = inv.build_answer("what is validate", hits, {}, SNAP, ["broken.py"])
    assert a.status == "uncertain" and not a.fresh
    assert any("ambiguous" in u for u in a.uncertainty) and any("broken.py" in u for u in a.uncertainty)


def test_impact_paths_are_directed_and_unresolved_links_not_proof():
    hits = [H("func:a.py:f", "f")]
    nb = {"func:a.py:f": [{"id": "func:b.py:g", "edge_type": "calls", "provenance": "extracted", "direction": "in", "path": "b.py", "start_line": 1},
                          {"id": "func_call:len", "edge_type": "calls", "provenance": "unresolved", "direction": "out"}]}
    a = inv.build_answer("what is the impact of f", hits, nb, SNAP, [])
    assert a.paths[0]["from"] == "func:b.py:g" and a.paths[0]["to"] == "func:a.py:f"
    assert any("unresolved" in u for u in a.uncertainty) and a.status == "uncertain"


def test_no_snapshot_never_claims_freshness():
    a = inv.build_answer("where is parse", [H("x", "parse")], {}, None, [])
    assert not a.fresh and a.status == "uncertain" and a.snapshot == "unpublished"


def test_ledger_never_claims_parity_without_runs():
    caps = [{"family": "python", "tier": "full_ast", "backend": "python_ast", "limitations": []},
            {"family": "rust", "tier": "limited_fallback", "backend": "regex_fallback", "limitations": ["regex"]}]
    ev = {"families": {"python": {"node_precision": 1.0, "node_recall": 1.0, "edge_precision": 1.0, "edge_recall": 1.0,
                                  "nodes": {"tp": 5, "fp": 0, "fn": 0}, "edges": {"tp": 8, "fp": 0, "fn": 0}}}}
    led = cl.build_ledger(caps, ev)
    states = {r["capability"]: r["state"] for r in led["rows"]}
    assert states["python"] == "measured" and states["rust"] == "limited" and states["pdf"] == "planned"
    assert led["unmeasured_languages"] == ["rust"] and led["comparison"]["state"] == "pending"
    assert not led["full_scope_claim_allowed"] and "acceptance-verified" not in states.values()
    assert "Full-scope parity claim allowed:** no" in cl.render_markdown(led)


