"""Tamper-resistant approval gates (DEV-243)."""

import json

import pytest

from agtoosa.security import approvals
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import hook_guard
from agtoosa.workflow import spec_authoring as sa


def make(root):
    return sa.create(root, "Add export", goal="g", proof="p", criteria=["a"], tasks=["t"])["story"]


def as_agent(monkeypatch):
    monkeypatch.setattr(approvals, "caller_identity", lambda *, from_hook=False: approvals.AGENT)


def test_agent_can_record_signed_spec_approval(tmp_path, monkeypatch):
    story = make(tmp_path)
    as_agent(monkeypatch)
    out = sa.approve(tmp_path, story, "bot")
    assert out["approved_by"] == "bot"
    assert approvals.record_path(tmp_path, story, "spec").is_file()
    assert approvals.verify(tmp_path, story, "spec", sa.find_spec(tmp_path, story)).valid


def test_env_var_cannot_promote_to_human(monkeypatch):
    monkeypatch.undo()  # use the real identity function
    monkeypatch.setenv("AGTOOSA_APPROVER", "human")
    monkeypatch.setenv("AGTOOSA_HUMAN", "1")
    assert approvals.caller_identity() == approvals.AGENT  # pytest stdin is not a TTY


def test_agent_marker_blocks_even_on_a_tty(monkeypatch):
    monkeypatch.undo()
    monkeypatch.setenv("CLAUDECODE", "1")
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    assert approvals.caller_identity() == approvals.AGENT


def test_hand_written_approval_is_rejected(tmp_path):
    story = make(tmp_path)
    path = sa.find_spec(tmp_path, story)
    forged = {"schema": 1, "story": story, "phase": "spec", "content_sha256": approvals.content_digest(path),
              "approver": "bot", "approved_at": "2026-01-01T00:00:00Z", "signature": "0" * 64}
    rec = approvals.record_path(tmp_path, story, "spec")
    rec.parent.mkdir(parents=True)
    rec.write_text(json.dumps(forged))
    assert approvals.verify(tmp_path, story, "spec", path).reason == "bad_signature"
    path.write_text(path.read_text().replace("**Status:** Planned", "**Status:** Build-ready"))
    with pytest.raises(bl.BuildError, match="signed approval"):
        bl.complete_task(tmp_path, story, "true")


def test_status_edit_alone_does_not_unlock_build(tmp_path):
    story = make(tmp_path)
    path = sa.find_spec(tmp_path, story)
    path.write_text(path.read_text().replace("**Status:** Planned", "**Status:** Build-ready"))
    with pytest.raises(bl.BuildError, match="no_approval"):
        bl.complete_task(tmp_path, story, "true")


def test_approval_for_v1_does_not_unlock_v2(tmp_path):
    story = make(tmp_path)
    sa.approve(tmp_path, story, "Navid")
    path = sa.find_spec(tmp_path, story)
    assert approvals.verify(tmp_path, story, "spec", path).valid
    path.write_text(path.read_text().replace("- **AC-1**: a", "- **AC-1**: a and b"))
    assert approvals.verify(tmp_path, story, "spec", path).reason == "content_changed"


def test_amend_after_approval_invalidates(tmp_path):
    story = make(tmp_path)
    sa.approve(tmp_path, story, "Navid")
    sa.amend(tmp_path, story, "scope change")
    assert not approvals.verify(tmp_path, story, "spec", sa.find_spec(tmp_path, story)).valid


def test_progress_ticks_and_evidence_keep_approval_valid(tmp_path):
    story = make(tmp_path)
    sa.approve(tmp_path, story, "Navid")
    path = sa.find_spec(tmp_path, story)
    path.write_text(path.read_text().replace("- [ ] **Task 1.1**", "- [x] **Task 1.1**") + "\n## Evidence\n\n- ok\n")
    assert approvals.verify(tmp_path, story, "spec", path).valid


def test_record_cannot_be_replayed_on_another_story(tmp_path):
    a, b = make(tmp_path), sa.create(tmp_path, "Other", criteria=["a"], tasks=["t"])["story"]
    sa.approve(tmp_path, a, "Navid")
    src = approvals.record_path(tmp_path, a, "spec")
    dst = approvals.record_path(tmp_path, b, "spec")
    dst.write_text(src.read_text())
    assert not approvals.verify(tmp_path, b, "spec", sa.find_spec(tmp_path, b)).valid


def test_hook_blocks_agent_writes_to_protected_state(tmp_path):
    for target in (".agtoosa/approvals/DEV-001.spec.json", ".agtoosa/policy.yml"):
        ev = {"tool_name": "Write", "tool_input": {"file_path": str(tmp_path / target), "content": "x"}}
        assert hook_guard.evaluate(ev, tmp_path).reason == "protected_state"
    bash = lambda c: hook_guard.evaluate({"tool_name": "Bash", "tool_input": {"command": c}}, tmp_path)
    assert bash("echo '{}' > .agtoosa/approvals/DEV-001.spec.json").reason == "protected_state"
    assert bash("cp x ~/.config/agtoosa/approval.key").reason == "protected_state"
    assert bash("agtoosa spec approve DEV-001 --by me").allow
    assert bash("agtoosa maintenance on because").reason == "approval_is_human_only"
    assert bash("cat .agtoosa/policy.yml").allow
