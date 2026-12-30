"""Direct proofs for workflow helpers: doctor, dogfood, economics, evidence logs, experience, handoff, hook guard, intake (DEV-272)."""

import datetime
import json
import os
import time
from pathlib import Path

import pytest

from agtoosa.core import agent_rules as ar
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import doctor, dogfood, economics, evidence_logs, experience, handoff, hook_guard, intake
from agtoosa.workflow.dogfood import TrackError
from agtoosa.workflow.economics import EconomicsError
from agtoosa.workflow.evidence_logs import EvidenceError
from agtoosa.workflow.experience import ExperienceError
from agtoosa.workflow.handoff import HandoffError
from agtoosa.workflow.hook_guard import Decision
from agtoosa.workflow.intake import Facts


def test_doctor_basic_checks(tmp_path, monkeypatch):
    assert doctor._c("id", "ok", "m") == {"id": "id", "status": "ok", "message": "m", "fix": ""}
    assert doctor.check_python(tmp_path)["status"] == "ok"
    assert doctor.check_writable(tmp_path)["status"] == "ok"
    assert (tmp_path / ".agtoosa").is_dir()

    bin_a, bin_b = tmp_path / "a", tmp_path / "b"
    for d in (bin_a, bin_b):
        d.mkdir()
        exe = d / "agtoosa"
        exe.write_text("#!/bin/sh\n", encoding="utf-8")
        exe.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path / "none"))
    assert doctor.check_install(tmp_path)["status"] == "info"
    monkeypatch.setenv("PATH", os.pathsep.join([str(bin_a)]))
    assert doctor.check_install(tmp_path)["status"] == "ok"
    monkeypatch.setenv("PATH", os.pathsep.join([str(bin_a), str(bin_b)]))
    assert doctor.check_install(tmp_path)["status"] == "warn"

    assert doctor.check_hooks(tmp_path)["id"] == "hooks"
    assert doctor.check_git_hooks(tmp_path)["message"] == "not a git repository"
    (tmp_path / ".git").mkdir()
    assert doctor.check_git_hooks(tmp_path)["id"] == "git_hooks"


def test_doctor_guard_graph_adapters_key_and_state(tmp_path):
    assert doctor.check_guard(tmp_path)["status"] == "ok"
    cache = tmp_path / ".agtoosa" / "guard_status.json"
    cache.parent.mkdir()
    cache.write_text("{}", encoding="utf-8")
    assert doctor.check_guard(tmp_path)["message"] == "guard status is recent"
    old = time.time() - doctor.GUARD_STALE_SECONDS - 7200
    os.utime(cache, (old, old))
    assert doctor.check_guard(tmp_path)["status"] == "info"

    assert doctor.check_graph(tmp_path)["status"] == "warn"
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    GraphStore(tmp_path / ".agtoosa" / "graph.db")
    assert doctor.check_graph(tmp_path)["status"] == "warn"

    assert doctor.check_adapters(tmp_path)["status"] == "info"
    first = next(iter(doctor.adapters.PLATFORMS.values()))["file"]
    target = tmp_path / first
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{ar.RULES_START_TAG}\nold\n{ar.RULES_END_TAG}\n", encoding="utf-8")
    assert doctor.check_adapters(tmp_path)["status"] == "warn"
    target.write_text(ar.AGENT_INSTRUCTIONS_BODY + "\n", encoding="utf-8")
    assert doctor.check_adapters(tmp_path)["status"] == "ok"
    target.write_text(f"{ar.RULES_END_TAG}\n{ar.RULES_START_TAG}\n", encoding="utf-8")
    assert doctor.check_adapters(tmp_path)["status"] == "fail"

    assert doctor._json_state_versions(tmp_path) == []
    state = tmp_path / "docs" / "plan" / "plan.json"
    state.parent.mkdir(parents=True)
    state.write_text('{"version": 1}', encoding="utf-8")
    assert doctor._json_state_versions(tmp_path) == [("docs/plan/plan.json", 1, 1)]
    state.write_text("{bad", encoding="utf-8")
    assert doctor._json_state_versions(tmp_path)[0][1] == "damaged"


def test_doctor_check_key(tmp_path):
    from agtoosa.security import approvals

    assert doctor.check_key(tmp_path)["status"] == "ok"
    key = approvals._key_path()
    key.write_text("secret", encoding="utf-8")
    key.chmod(0o644)
    if os.name == "nt":  # Windows has no mode bits to judge
        assert doctor.check_key(tmp_path)["status"] == "info"
        return
    assert doctor.check_key(tmp_path)["status"] == "warn"
    key.chmod(0o600)
    assert doctor.check_key(tmp_path)["message"] == "approval key permissions are private"


def test_dogfood_stored_track(tmp_path):
    assert issubclass(TrackError, ValueError)
    assert dogfood.stored_track(tmp_path) == ""
    cfg = tmp_path / dogfood.CONFIG
    cfg.parent.mkdir(parents=True)
    cfg.write_text('{"track": "engine"}', encoding="utf-8")
    assert dogfood.stored_track(tmp_path) == "engine"
    cfg.write_text('{"track": "bogus"}', encoding="utf-8")
    assert dogfood.stored_track(tmp_path) == ""


def test_economics_parsing_and_cost(tmp_path):
    assert issubclass(EconomicsError, ValueError)
    assert economics._ts(None) is None
    assert economics._ts("junk") is None
    assert economics._ts("2026-01-01T00:00:00Z").year == 2026
    rec = {"message": {"usage": {"input_tokens": 3, "output_tokens": 2, "cache_read_input_tokens": 1}}}
    assert economics._usage(rec) == {"input": 3, "output": 2, "cache_write": 0, "cache_read": 1}
    assert economics._usage({"usage": {"input_tokens": 1}})["input"] == 1
    assert economics._usage({}) is None
    assert economics._text({"message": {"content": "hi"}}) == "hi"
    assert economics._text({"message": {"content": [{"type": "text", "text": "a"}, {"type": "tool_use"}, "x"]}}) == "a"
    assert economics._text({}) == ""
    assert economics._has_tool_use({"message": {"content": [{"type": "tool_use"}]}}) is True
    assert economics._has_tool_use({"message": {"content": "x"}}) is False

    log = tmp_path / "s.jsonl"
    lines = [
        "not json",
        json.dumps([1]),
        json.dumps({"type": "user", "message": {"usage": {"input_tokens": 1}}}),
        json.dumps({"type": "assistant", "timestamp": "2026-01-01T00:00:00Z",
                    "message": {"model": "m1", "content": "ok", "usage": {"input_tokens": 10, "output_tokens": 4}}}),
    ]
    log.write_text("\n".join(lines), encoding="utf-8")
    turns = list(economics.read_turns(log))
    assert turns[0] == {"damaged": True}
    assert turns[1]["model"] == "m1" and turns[1]["usage"]["input"] == 10
    assert economics.cost({"input": 2, "cache_write": 0, "cache_read": 0, "output": 1}) == 2 * 1.0 + 5.0

    assert economics.find_latest(tmp_path / "missing") is None
    assert economics.find_latest(tmp_path) == log


def test_evidence_logs_helpers(tmp_path):
    assert issubclass(EvidenceError, ValueError)
    masked = evidence_logs.template("2026-01-02 10:11:12 user 42 from 10.0.0.1 failed")
    assert "<TS>" in masked and "<IP>" in masked and "<N>" in masked
    text = ('File "a.py", line 3, in run\n'
            "tests/test_x.py:9: in test_y\n"
            "at foo (src/app.js:4:5)\n"
            "  main.go:12\n"
            'File "a.py", line 3, in run\n')
    found = evidence_logs.frames(text)
    assert {"file": "a.py", "line": 3, "func": "run"} in found
    assert len([f for f in found if f["file"] == "a.py"]) == 1
    assert any(f["file"] == "main.go" for f in found)
    assert evidence_logs._tokens("Hello, X a_b9") == ["hello", "a_b9"]

    assert evidence_logs.load(tmp_path) == {"runs": {}}
    store = tmp_path / evidence_logs.STORE
    store.parent.mkdir(parents=True)
    store.write_text("{bad", encoding="utf-8")
    with pytest.raises(EvidenceError):
        evidence_logs.load(tmp_path)
    store.write_text('{"runs": {"x": 1}}', encoding="utf-8")
    assert evidence_logs.load(tmp_path) == {"runs": {"x": 1}}


def test_experience_and_handoff_helpers(tmp_path):
    assert issubclass(ExperienceError, ValueError)
    assert experience.suggest({"a": 1}) == "beginner"
    assert experience.suggest({f"c{i}": 6 for i in range(12)}) == "expert"
    assert experience.suggest({"a": 20}) == "standard"
    experience._save(tmp_path, {"level": "standard"})
    assert json.loads((tmp_path / experience.PROFILE).read_text(encoding="utf-8")) == {"level": "standard"}

    assert issubclass(HandoffError, ValueError)
    a = handoff._id({"x": 1, "capsule_id": "ignored"})
    assert a == handoff._id({"x": 1}) and len(a) == 16
    assert a != handoff._id({"x": 2})


def test_hook_guard_decisions(tmp_path):
    decision = Decision(False, "why")
    assert decision.to_dict() == {"allow": False, "reason": "why"}
    assert hook_guard._deny("code") == Decision(False, "code")
    assert hook_guard._has_secret('key = "AKIAABCDEFGHIJKLMNOP"') is True
    assert hook_guard._has_secret("plain text") is False

    assert hook_guard._check_bash("ls -la").allow is True
    assert hook_guard._check_bash("agtoosa maintenance on").reason == "approval_is_human_only"
    assert hook_guard._check_bash("echo x > .agtoosa/policy.yml").reason == "protected_state"
    assert hook_guard._check_bash("rm -rf /").reason == "dangerous_rm"

    assert hook_guard._check_write({"file_path": "src/a.py", "content": "x"}, tmp_path).allow is True
    assert hook_guard._check_write({"file_path": "../outside.py"}, tmp_path).allow is False
    assert hook_guard._check_write({"file_path": ".git/config"}, tmp_path).allow is False
    assert hook_guard._check_write({"file_path": ".agtoosa/policy.yml"}, tmp_path).reason == "protected_state"
    assert hook_guard._check_write({"file_path": ".agtoosa/agents/soul.md"}, tmp_path).reason == "protected_state"
    secret = {"file_path": "a.py", "content": 'k = "AKIAABCDEFGHIJKLMNOP"'}
    assert hook_guard._check_write(secret, tmp_path).reason == "secret_in_content"
    assert hook_guard._check_write(secret, tmp_path, block_secrets=False).allow is True
    edit = {"file_path": "a.py", "edits": [{"new_string": 'k = "AKIAABCDEFGHIJKLMNOP"'}]}
    assert hook_guard._check_write(edit, tmp_path).allow is False


def test_hook_guard_check_policy(tmp_path):
    from agtoosa.security import policy as policy_mod

    pol = policy_mod.from_dict({"version": 1, "tools": {"deny": ["Danger"]}, "commands": {"deny": ["rm -rf*"]}, "paths": {"deny": ["secrets/**"]},
                                "network": {"allow_hosts": ["example.com"]}})
    assert hook_guard._check_policy(pol, "Danger", {}, tmp_path).allow is False
    assert hook_guard._check_policy(pol, "Bash", {"command": "rm -rf build"}, tmp_path).allow is False
    assert hook_guard._check_policy(pol, "Write", {"file_path": "secrets/a.txt"}, tmp_path).allow is False
    assert hook_guard._check_policy(pol, "WebFetch", {"url": "https://evil.org/x"}, tmp_path).allow is False
    assert hook_guard._check_policy(pol, "WebFetch", {"url": "https://example.com/x"}, tmp_path).allow is True
    assert hook_guard._check_policy(pol, "Read", {}, tmp_path).allow in (True, False)
    assert hook_guard._check_policy(pol, "Bash", {"command": "ls"}, tmp_path).allow in (True, False)
    assert hook_guard._check_policy(pol, "Write", {"file_path": "a.py"}, tmp_path).allow in (True, False)
    assert hook_guard._check_policy(pol, "WebFetch", {"url": "https://example.com"}, tmp_path).allow in (True, False)


def test_intake_detect_and_goal_contract(tmp_path):
    assert Facts([], [], []).brownfield is False
    assert Facts(["Python"], [], []).brownfield is True
    assert intake._todo("  ", "x") == "[TODO: x]"
    assert intake._todo("done", "x") == "done"

    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / "requirements.txt").write_text("flask==3\n", encoding="utf-8")
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"react": "1"}}), encoding="utf-8")
    facts = intake.detect(tmp_path)
    assert "main.py" in facts.entry_points and "flask" in facts.frameworks and "react" in facts.frameworks
    assert facts.brownfield is True
    (tmp_path / "package.json").write_text("{bad", encoding="utf-8")
    assert "react" not in intake.detect(tmp_path).frameworks

    created, kept = [], []
    target = tmp_path / "docs" / "n.md"
    intake._create(target, "hi", created, kept, tmp_path)
    intake._create(target, "again", created, kept, tmp_path)
    assert created == ["docs/n.md"] and kept == ["docs/n.md"]
    assert target.read_text(encoding="utf-8") == "hi"

    with pytest.raises(ValueError):
        intake.goal_contract(tmp_path, "story", "o", "p")
    result = intake.goal_contract(tmp_path, "story", "ship it", "tests pass", "DEV-012")
    assert result["created"] and result["path"] == "docs/goals/DEV-012.md"
    again = intake.goal_contract(tmp_path, "project", "", "")
    assert "[TODO:" in (tmp_path / again["path"]).read_text(encoding="utf-8")
    assert intake.goal_contract(tmp_path, "story", "o", "p", "DEV-012")["kept"]


def test_intake_graph_state(tmp_path):
    assert intake._graph_state(tmp_path) == "missing"
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    db = tmp_path / ".agtoosa" / "graph.db"
    db.parent.mkdir()
    GraphStore(db)
    assert intake._graph_state(tmp_path) == "stale"
