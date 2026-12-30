"""Evidence decision core (DEV-217)."""

import sys

import pytest

from agtoosa.cli.main import main
from agtoosa.core import evidence as ev
from agtoosa.workflow import spec_authoring as sa

OK = f'{sys.executable} -c "raise SystemExit(0)"'
BAD = f'{sys.executable} -c "raise SystemExit(3)"'


@pytest.fixture
def story(tmp_path):
    return tmp_path, sa.create(tmp_path, "Thing", goal="g", proof="p", criteria=["one", "two"], tasks=["t"])["story"]


def states(root, sid):
    return {r["criterion"]: r["state"] for r in ev.status(root, sid)["obligations"]}


def test_default_is_missing_and_guard_refuses(story):
    root, sid = story
    assert states(root, sid) == {"AC-1": ev.MISSING, "AC-2": ev.MISSING}
    assert len(ev.guard_completion(root, sid)) == 2


def test_pass_proves_and_later_failure_contradicts(story):
    root, sid = story
    ev.run(root, sid, "AC-1", OK)
    assert states(root, sid)["AC-1"] == ev.PROVEN
    ev.run(root, sid, "AC-1", BAD)
    assert states(root, sid)["AC-1"] == ev.CONTRADICTED
    ev.run(root, sid, "AC-1", OK)
    assert states(root, sid)["AC-1"] == ev.PROVEN


def test_claim_is_never_proof(story):
    root, sid = story
    ev.claim(root, sid, "AC-1", "looks fine to me")
    assert states(root, sid)["AC-1"] == ev.CLAIMED
    ev.run(root, sid, "AC-2", OK)
    assert not ev.status(root, sid)["complete"]


def test_complete_only_when_all_proven(story):
    root, sid = story
    ev.run(root, sid, "AC-1", OK)
    ev.run(root, sid, "AC-2", OK)
    assert ev.status(root, sid)["complete"] and ev.guard_completion(root, sid) == []


def test_changed_spec_invalidates_old_evidence_but_ticks_do_not(story):
    root, sid = story
    ev.run(root, sid, "AC-1", OK)
    path = sa.find_spec(root, sid)
    path.write_text(path.read_text(encoding="utf-8").replace("- [ ] **Task 1.1**", "- [x] **Task 1.1**"), encoding="utf-8")
    assert states(root, sid)["AC-1"] == ev.PROVEN
    path.write_text(path.read_text(encoding="utf-8").replace("**AC-1**: one", "**AC-1**: one and more"), encoding="utf-8")
    assert states(root, sid)["AC-1"] == ev.MISSING


def test_unknown_criterion_and_damaged_ledger(story):
    root, sid = story
    with pytest.raises(ev.EvidenceError):
        ev.run(root, sid, "AC-9", OK)
    ev.run(root, sid, "AC-1", OK)
    with ev.ledger_path(root, sid).open("a", encoding="utf-8") as fh:
        fh.write("not json\n")
    assert states(root, sid)["AC-1"] == ev.PROVEN


def test_cli_check_exit_codes(story, capsys):
    root, sid = story
    assert main(["-C", str(root), "evidence", "check", sid]) == 1
    assert main(["-C", str(root), "evidence", "run", sid, "AC-1", OK]) == 0
    assert main(["-C", str(root), "evidence", "run", sid, "AC-2", BAD]) == 1
    assert main(["-C", str(root), "evidence", "run", sid, "AC-2", OK]) == 0
    assert main(["-C", str(root), "evidence", "check", sid]) == 0


def test_ship_require_evidence_uses_the_ledger(story):
    from agtoosa.core.lifecycle import LifecycleEngine
    from agtoosa.graph.store import GraphStore

    root, sid = story
    path = sa.find_spec(root, sid)
    path.write_text(path.read_text(encoding="utf-8").replace("- [ ] **Task 1.1**", "- [x] **Task 1.1**"), encoding="utf-8")
    assert main(["-C", str(root), "graph", "build"]) == 0
    engine = LifecycleEngine(GraphStore(root / ".agtoosa/graph.db"), root)
    ok, reasons = engine.verify_ship_proof(sid, require_evidence=True)
    assert not ok and any("AC-1 is missing" in r for r in reasons)
    ev.run(root, sid, "AC-1", OK)
    ev.run(root, sid, "AC-2", OK)
    ok, reasons = engine.verify_ship_proof(sid, require_evidence=True)
    assert ok, reasons
