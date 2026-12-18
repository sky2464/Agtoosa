"""agi-status: read-only engine-track status skill for developing Agtoosa itself."""

from agtoosa.workflow import workflow_skills as ws


def test_agi_status_is_a_read_only_engine_track_skill():
    skill = next(w for w in ws.WORKFLOWS if w.name == "agi-status")
    assert "agtoosa track --request engine" in skill.body and "stop" in skill.body
    assert "EPIC-002" in skill.body and "agtoosa ledger" in skill.body
    assert "docs/knowledge-coverage.md" in skill.body
    assert "read-only" in skill.body.lower() and "do not edit files" in skill.body.lower()
    assert ws.validate() == []
