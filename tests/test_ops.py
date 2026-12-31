import datetime
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.core import local_process
from agtoosa.security import approvals
from agtoosa.workflow import agent_memory as am
from agtoosa.workflow import economics as ec
from agtoosa.workflow import live_status as ls
from agtoosa.workflow import maintainer as mt
from agtoosa.workflow import run_queue as rq

UTC = datetime.timezone.utc


def _turn(ts, inp, cw, cr, out, text="", tool=False):
    content = [{"type": "text", "text": text}] + ([{"type": "tool_use", "name": "Read"}] if tool else [])
    return json.dumps({"type": "assistant", "timestamp": ts, "message": {"content": content, "usage": {
        "input_tokens": inp, "cache_creation_input_tokens": cw, "cache_read_input_tokens": cr, "output_tokens": out}}})


def _transcript(tmp_path, lines):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


# ---- economics (DEV-248) ----
def test_report_ratio_top_turns_and_chatter(tmp_path):
    p = _transcript(tmp_path, [
        _turn("2026-01-01T10:00:00Z", 10, 1000, 0, 200, "plan", True),
        _turn("2026-01-01T10:01:00Z", 10, 0, 1000, 20, "ok"),
        _turn("2026-01-01T10:02:00Z", 10, 0, 1000, 800, "big answer"),
        "not json at all",
    ])
    res = ec.report(p, top=2)
    assert res["turns"] == 3 and res["damaged_lines"] == 1
    assert res["cache_read_ratio"] == pytest.approx(2000 / 3030, abs=0.001)
    assert res["top_turns"][0]["turn"] == 3 and len(res["top_turns"]) == 2
    assert res["chatter_turns"] == [2]
    assert set(res["cost_by_kind"]) == {"input", "cache_write", "cache_read", "output"}


def test_resume_check_warns_only_when_big_and_idle(tmp_path):
    p = _transcript(tmp_path, [_turn("2026-01-01T10:00:00Z", 10, 0, 200000, 5, "x")])
    soon = datetime.datetime(2026, 1, 1, 10, 10, tzinfo=UTC)
    late = datetime.datetime(2026, 1, 1, 13, 0, tzinfo=UTC)
    assert not ec.resume_check(p, now=soon)["warn"]
    res = ec.resume_check(p, now=late)
    assert res["warn"] and "context compile" in res["advice"]
    small = _transcript(tmp_path, [_turn("2026-01-01T10:00:00Z", 10, 0, 1000, 5, "x")])
    assert not ec.resume_check(small, now=late)["warn"]


def test_economics_empty_transcript_is_an_error(tmp_path):
    p = _transcript(tmp_path, ["{}"])
    with pytest.raises(ec.EconomicsError):
        ec.report(p)


def test_economics_cli(tmp_path, capsys):
    p = _transcript(tmp_path, [_turn("2026-01-01T10:00:00Z", 10, 100, 0, 5, "x")])
    assert main(["economics", "report", str(p), "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["turns"] == 1
    assert main(["economics", "report", str(tmp_path / "missing.jsonl")]) == 3


# ---- run queue (DEV-249) ----
def test_limit_error_pauses_and_resumes_without_loss(tmp_path):
    rq.enqueue(tmp_path, ["a"])
    rq.enqueue(tmp_path, ["b"])
    t0 = datetime.datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    calls = []

    def executor(item):
        calls.append(item["argv"][0])
        if item["argv"][0] == "a" and len(calls) == 1:
            return {"exit_code": 1, "output": "Usage limit reached. Your limit resets in 10 minutes"}
        return {"exit_code": 0, "output": ""}

    assert rq.run_pending(tmp_path, executor, now=lambda: t0) == 1
    st = rq.status(tmp_path, t0)
    assert st["paused"] and st["counts"]["waiting"] == 2 and st["counts"]["failed"] == 0
    assert rq.claim(tmp_path, t0 + datetime.timedelta(minutes=5)) == []
    later = t0 + datetime.timedelta(minutes=11)
    assert rq.run_pending(tmp_path, executor, now=lambda: later) == 2
    st = rq.status(tmp_path, later)
    assert st["counts"]["done"] == 2 and not st["paused"]
    assert [i["attempts"] for i in st["items"]] == [1, 1]


def test_concurrency_cap_and_restart_survival(tmp_path):
    for n in "abc":
        rq.enqueue(tmp_path, [n])
    rq.set_concurrency(tmp_path, 2)
    assert len(rq.claim(tmp_path)) == 2
    assert rq.claim(tmp_path) == []
    assert rq.status(tmp_path)["counts"]["running"] == 2
    data = json.loads((tmp_path / rq.QUEUE).read_text(encoding="utf-8"))
    for it in data["items"]:
        if it["state"] == "running":
            it["pid"] = 2 ** 22 + 12345
    (tmp_path / rq.QUEUE).write_text(json.dumps(data), encoding="utf-8")
    assert rq.recover(tmp_path) == 2
    assert rq.status(tmp_path)["counts"]["waiting"] == 3


def test_queue_live_owner_survives_clock_jumps(tmp_path, monkeypatch, capsys):  # DEV-357 AC-1
    start = datetime.datetime(2026, 1, 1, tzinfo=UTC)
    rq.enqueue(tmp_path, ["never-run"], max_seconds=10 * 3600)
    item, = rq.claim(tmp_path, start)
    monkeypatch.setattr(rq, "_now", lambda: start + datetime.timedelta(hours=7))
    args = ["-C", str(tmp_path), "queue"]
    assert main(args + ["status", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["counts"]["running"] == 1
    assert main(args + ["run"]) == 0
    assert "Ran 0" in capsys.readouterr().out
    for hours in (-24, 7, 48):
        assert rq.recover(tmp_path, start + datetime.timedelta(hours=hours)) == 0
    assert rq.status(tmp_path)["items"] == [item]


@pytest.mark.parametrize("legacy", [True, False])
def test_queue_recover_once_and_fence_old_finish(tmp_path, monkeypatch, legacy):  # DEV-357 AC-1
    start = datetime.datetime(2026, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(rq, "_process_start_time", lambda pid: "original")
    rq.enqueue(tmp_path, ["job"])
    old, = rq.claim(tmp_path, start)
    if legacy:
        data = rq._load(tmp_path)
        del data["items"][0]["claim_id"], data["items"][0]["owner_started"]
        rq._save(tmp_path, data)
        assert rq.recover(tmp_path, start + datetime.timedelta(days=1)) == 0
        monkeypatch.setattr(rq, "_alive", lambda pid: False)
    else:
        monkeypatch.setattr(rq, "_process_start_time", lambda pid: "reused")
        with pytest.raises(rq.QueueError, match="stale claim"):
            rq.finish(tmp_path, old["id"], 0, claim_id=old["claim_id"])

    barrier = threading.Barrier(2)

    def recover(_):
        barrier.wait(timeout=5)
        return rq.recover(tmp_path, start)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(recover, range(2))) == [0, 1]
    monkeypatch.setattr(rq, "_alive", lambda pid: True)
    new, = rq.claim(tmp_path, start)
    assert old["claim_id"] != new["claim_id"]
    for state in ("running", "done"):
        before = rq.status(tmp_path)
        assert before["items"][0]["state"] == state
        with pytest.raises(rq.QueueError, match="stale claim"):
            rq.finish(tmp_path, old["id"], 1, "usage limit", claim_id=None if legacy else old["claim_id"])
        assert rq.status(tmp_path) == before
        if state == "running":
            rq.finish(tmp_path, new["id"], 0, claim_id=new["claim_id"])


def test_failing_item_stops_after_max_attempts(tmp_path):
    rq.enqueue(tmp_path, ["x"])
    rq.run_pending(tmp_path, lambda it: {"exit_code": 2, "output": "boom"})
    st = rq.status(tmp_path)
    assert st["items"][0]["state"] == "failed" and st["items"][0]["attempts"] == rq.MAX_ATTEMPTS


def test_queue_waits_while_windows_removes_the_last_lock(tmp_path, monkeypatch):  # DEV-350 AC-1 AC-2
    real, denied = os.mkdir, []

    def mkdir(path, *args, **kwargs):
        if Path(path).name == "lock" and not denied:
            denied.append(path)
            raise PermissionError(13, "Access is denied")
        return real(path, *args, **kwargs)

    (tmp_path / ".agtoosa/queue").mkdir(parents=True)
    monkeypatch.setattr(rq.os, "mkdir", mkdir)
    if os.name == "nt":
        rq.enqueue(tmp_path, ["c"])
        assert denied and len(rq.status(tmp_path)["items"]) == 1
    else:  # elsewhere a refused folder is a real error, reported at once
        with pytest.raises(PermissionError):
            rq.enqueue(tmp_path, ["c"])


def test_a_replace_that_windows_refuses_is_tried_again(tmp_path, monkeypatch):  # DEV-350 AC-2 AC-3
    real, tries = os.replace, []

    def refuse(times):
        def replace(src, dst):
            tries.append(dst)
            if len(tries) <= times:
                raise PermissionError(13, "Access is denied")
            return real(src, dst)
        tries.clear()
        monkeypatch.setattr(local_process.os, "replace", replace)

    new, target = tmp_path / "a.tmp", tmp_path / "a.json"
    new.write_text("new", encoding="utf-8")
    refuse(1)
    with pytest.raises(PermissionError):  # elsewhere it is a real error, reported at once
        local_process.replace_when_free(new, target, windows=False)
    assert len(tries) == 1
    refuse(3)
    local_process.replace_when_free(new, target, windows=True)
    assert len(tries) == 4 and target.read_text(encoding="utf-8") == "new"
    refuse(10**9)
    new.write_text("newer", encoding="utf-8")
    with pytest.raises(PermissionError):  # a target that stays closed ends the wait
        local_process.replace_when_free(new, target, windows=True, wait_seconds=0.05)
    assert target.read_text(encoding="utf-8") == "new"


def test_queue_is_safe_under_threads(tmp_path):  # DEV-350 AC-1
    def add(i):
        rq.enqueue(tmp_path, [f"c{i}"])
    ts = [threading.Thread(target=add, args=(i,)) for i in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(rq.status(tmp_path)["items"]) == 8


def test_parse_reset_forms():
    now = datetime.datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    assert rq.parse_reset("resets in 2 hours", now) == now + datetime.timedelta(hours=2)
    assert rq.parse_reset("limit resets at 3pm", now).hour == 15
    assert rq.parse_reset("nothing", now) is None
    assert rq.is_limit_error("HTTP 429 too many requests") and not rq.is_limit_error("syntax error")


@pytest.mark.parametrize("cap", [1, 2])
def test_drain_respects_cap_across_competing_drains(tmp_path, cap):  # DEV-359 AC-1
    rq.set_concurrency(tmp_path, cap)
    for argv in ("a", "b", "c"):
        rq.enqueue(tmp_path, [argv])
    started = threading.Barrier(cap + 1)
    release = threading.Event()
    calls = []

    def execute(item):
        calls.append(item["id"])
        if item["id"] <= cap:
            started.wait(timeout=10)
            if not release.wait(timeout=10):
                raise RuntimeError("blocked")
        return {"exit_code": 0}

    with ThreadPoolExecutor(max_workers=1) as pool:
        first = pool.submit(rq.run_pending, tmp_path, execute)
        try:
            started.wait(timeout=10)
            assert rq.run_pending(tmp_path, execute) == 0
            assert sorted(calls) == list(range(1, cap + 1))
            assert rq.status(tmp_path)["counts"]["waiting"] == 3 - cap
        finally:
            release.set()
        assert first.result(timeout=10) == 3
    assert sorted(calls) == [1, 2, 3]
    assert rq.status(tmp_path)["counts"]["done"] == 3


def test_drain_pause_preserves_inflight_completion(tmp_path, monkeypatch):  # DEV-359 AC-1
    rq.set_concurrency(tmp_path, 2)
    for argv in ("limited", "running", "waiting"):
        rq.enqueue(tmp_path, [argv])
    now = datetime.datetime.now(UTC)
    paused = threading.Event()
    finish = rq.finish
    started = threading.Barrier(2)

    def notify(*args, **kwargs):
        result = finish(*args, **kwargs)
        if result["limit_hits"]:
            paused.set()
        return result

    def execute(item):
        started.wait(timeout=10)
        if item["id"] == 1:
            return {"exit_code": 1, "output": "rate limit resets in 1 minute"}
        return {"exit_code": 0 if paused.wait(timeout=10) else 1}

    monkeypatch.setattr(rq, "finish", notify)
    assert rq.run_pending(tmp_path, execute, lambda: now) == 2
    assert [it["state"] for it in rq.status(tmp_path)["items"]] == ["waiting", "done", "waiting"]
    assert rq.run_pending(tmp_path, lambda it: {"exit_code": 0}, lambda: now + datetime.timedelta(minutes=2)) == 2
    assert rq.status(tmp_path)["counts"]["done"] == 3


def test_drain_executor_error_finishes_claim(tmp_path):  # DEV-359 AC-1
    rq.enqueue(tmp_path, ["broken"])

    def broken(item):
        raise RuntimeError("private")

    assert rq.run_pending(tmp_path, broken) == rq.MAX_ATTEMPTS
    item, = rq.status(tmp_path)["items"]
    assert item["state"] == "failed" and item["claim_id"] is None
    assert "private" not in item["last_error"]


@pytest.mark.parametrize("as_json", [False, True])
def test_queue_cli_drain_outcomes(tmp_path, monkeypatch, capsys, as_json):  # DEV-359 AC-2
    from agtoosa.cli import ops_cmds

    def execute(item, root):
        name = item["name"]
        if name == "pause":
            return {"exit_code": 1, "output": "usage limit"}
        return {"exit_code": int(name == "bad" or (name == "retry" and not item["attempts"]))}

    def check(rc, attempts, done, failed, waiting, paused=False):
        args = ["-C", str(tmp_path), "queue", "run"] + (["--json"] if as_json else [])
        assert main(args) == rc
        output = capsys.readouterr().out
        ran = done + failed + waiting
        if as_json:
            data = json.loads(output)
            assert [data[k] for k in ("ran", "attempts", "done", "failed", "waiting", "paused")] == [
                ran, attempts, done, failed, waiting, paused]
            assert bool(data["paused_until"]) == paused
        else:
            assert f"Ran {ran} item(s) in {attempts} attempt(s)" in output
            assert f"done {done}, failed {failed}, waiting {waiting}" in output
            assert ("Paused until" in output) == paused

    monkeypatch.setattr(ops_cmds, "_execute", execute)
    for name in ("bad", "retry", "good"):
        rq.enqueue(tmp_path, [name])
    check(1, rq.MAX_ATTEMPTS + 3, 2, 1, 0)
    rq.enqueue(tmp_path, ["retry"])
    check(0, 2, 1, 0, 0)
    check(0, 0, 0, 0, 0)
    rq.enqueue(tmp_path, ["pause"])
    check(0, 1, 0, 0, 1, True)
    check(0, 0, 0, 0, 0, True)


def test_queue_cli_recovered_job_exhausts_limit_budget(tmp_path, monkeypatch, capsys):  # DEV-369 AC-3
    from agtoosa.cli import ops_cmds

    now = datetime.datetime(2026, 1, 1, tzinfo=UTC)
    monkeypatch.setattr(rq, "_now", lambda: now)
    rq.enqueue(tmp_path, ["limited"])
    abandoned, = rq.claim(tmp_path)
    alive = rq._owner_alive
    monkeypatch.setattr(rq, "_owner_alive", lambda it: it["claim_id"] != abandoned["claim_id"] and alive(it))
    rq.enqueue(tmp_path, ["peer"])
    calls = []

    def execute(item, root):
        calls.append(item["name"])
        if item["name"] == "peer":
            return {"exit_code": 0}
        return {"exit_code": 1, "output": "429 resets in 2 seconds"}

    def run(expected_code):
        assert main(["-C", str(tmp_path), "queue", "run", "--json"]) == expected_code
        return json.loads(capsys.readouterr().out)

    monkeypatch.setattr(ops_cmds, "_execute", execute)
    for hit in range(1, rq.MAX_LIMIT_HITS + 1):
        last = hit == rq.MAX_LIMIT_HITS
        result = run(int(last))
        assert result["done"] == int(hit == 2)
        assert result["failed"] == int(last) and result["waiting"] == int(not last)
        assert result["attempts"] == 1 + result["done"]
        now += datetime.timedelta(seconds=1)
        paused = run(0)
        assert paused["paused"] and paused["attempts"] == 0
        now += datetime.timedelta(seconds=1)
    assert run(0)["ran"] == 0
    assert calls == ["limited", "peer"] + ["limited"] * (rq.MAX_LIMIT_HITS - 1)
    limited, peer = rq.status(tmp_path)["items"]
    assert limited["state"] == "failed" and limited["attempts"] == 0
    assert peer["state"] == "done" and peer["attempts"] == 1


def test_queue_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["queue", "add", "echo", "hi", "--name", "n"]) == 0
    assert main(["queue", "run"]) == 0
    capsys.readouterr()
    assert main(["queue", "status", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["counts"]["done"] == 1


def test_queue_workspace_and_default(tmp_path, monkeypatch):  # DEV-357 AC-2
    caller, target = tmp_path / "caller root", tmp_path / "second root"
    for root in (caller, target):
        root.mkdir()
        (root / "input").write_text(root.name, encoding="utf-8")
        (root / "copy.py").write_text(
            "from pathlib import Path\nPath('output').write_bytes(Path('input').read_bytes())", encoding="utf-8")
    monkeypatch.chdir(caller)
    for root, args in ((target, ["-C", str(target)]), (caller, [])):
        assert main(args + ["queue", "add", sys.executable, "copy.py"]) == 0
        assert main(args + ["queue", "run"]) == 0
        assert Path.cwd() == caller.resolve()
        assert (root / "output").read_text(encoding="utf-8") == root.name
        if root == target:
            assert not (caller / "output").exists()
    missing = tmp_path / "missing root"
    assert main(["-C", str(missing), "queue", "run"]) != 0
    assert not missing.exists() and Path.cwd() == caller.resolve()


@pytest.mark.parametrize("code", [124, 127])
def test_queue_child_failure_keeps_parent_directory(tmp_path, code):  # DEV-357 AC-2
    caller = Path.cwd()
    argv = [sys.executable, "-c", "import time; time.sleep(10)"] if code == 124 else ["no-such-queue-binary"]
    rq.enqueue(tmp_path, argv, max_seconds=0.1)
    assert main(["-C", str(tmp_path), "queue", "run"]) == 1
    assert Path.cwd() == caller
    item, = rq.status(tmp_path)["items"]
    assert (item["state"], item["exit_code"], item["attempts"]) == ("failed", code, rq.MAX_ATTEMPTS)


# ---- live status (DEV-250) ----
def test_phrases_come_from_a_fixed_vocabulary_and_ignore_content():
    secret = {"tool_name": "Read", "tool_input": {"file_path": "/home/x/secret-plan.md"}}
    assert ls.phrase(secret) == "reading files"
    assert ls.phrase({"tool_name": "Bash", "tool_input": {"command": "pytest -q"}}) == "running tests"
    assert ls.phrase({"tool_name": "Bash", "tool_input": {"command": "rm -rf /tmp/x"}}) == "running a command"
    assert ls.phrase({"nope": 1}) == "working" and ls.phrase({"tool_name": "Weird"}) == "working"


def test_record_writes_no_content_and_idles(tmp_path):
    now = datetime.datetime(2026, 1, 1, 10, 0, tzinfo=UTC)
    ls.record(tmp_path, {"tool_name": "Edit", "tool_input": {"file_path": "secret.txt", "new_string": "TOKEN"}}, now)
    raw = (tmp_path / ls.STATE).read_text(encoding="utf-8")
    assert "secret" not in raw and "TOKEN" not in raw
    assert ls.read(tmp_path, now)["state"] == "editing files"
    assert ls.read(tmp_path, now + datetime.timedelta(minutes=30))["state"] == "idle"


def test_record_never_raises_even_with_a_broken_sink(tmp_path):
    (tmp_path / ".agtoosa").write_text("a file where a directory should be", encoding="utf-8")
    assert ls.record(tmp_path, {"tool_name": "Read"}) is None
    assert ls.read(tmp_path)["state"] == "no run seen"


def test_webhook_needs_https_and_policy(tmp_path):
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / ls.CONFIG).write_text("http://insecure.example/hook\n", encoding="utf-8")
    assert ls.record(tmp_path, {"tool_name": "Read"}) == "reading files"


# ---- maintainer (DEV-251) ----
MANIFEST = {"repos": {"a/one": {"profile": "library", "visibility": "public", "max_open_prs": 2, "max_issues_per_run": 1},
                      "b/two": {"profile": "app", "visibility": "private", "max_open_prs": 2, "max_issues_per_run": 3}}}


def test_validator_rejects_bad_manifests():
    assert mt.validate(MANIFEST) == []
    bad = {"repos": {"nonsense": {"profile": "cloud", "visibility": "secret", "max_open_prs": -1}}}
    assert len(mt.validate(bad)) >= 3
    leaky = {"repos": {"a/x": {"profile": "app", "visibility": "public", "max_open_prs": 1, "report": "full"}}}
    assert mt.validate(leaky)


def test_circuit_breaker_dedupe_cap_and_single_fix_repo():
    facts = {"a/one": {"head_sha": "aaaa1111", "open_prs": 2}, "b/two": {"head_sha": "bbbb2222", "open_prs": 0}}
    p = mt.plan(MANIFEST, {"rotation": 0, "repos": {}}, facts, {"a/one": ["x"], "b/two": ["t1", "t2", "t1"]})
    assert p["repos"]["a/one"]["breaker_open"] and p["repos"]["a/one"]["issues_to_file"] == []
    assert p["repos"]["b/two"]["issues_to_file"] == ["t1", "t2"]
    assert [n for n, r in p["repos"].items() if r["carries_fix_work"]] == ["b/two"]
    state = mt.apply_results({"rotation": 0, "repos": {}}, p, {"b/two": ["t1"]}, MANIFEST)
    assert state["repos"]["b/two"]["last_reviewed_sha"] == "bbbb2222"
    again = mt.plan(MANIFEST, state, facts, {"b/two": ["t1", "t3"]})
    assert again["repos"]["b/two"]["issues_to_file"] == ["t3"] and again["repos"]["b/two"]["review_from"] == "bbbb2222"


def test_public_report_has_counts_only_and_missing_facts_skip():
    facts = {"a/one": {"head_sha": "aaaa1111", "open_prs": 0}}
    p = mt.plan(MANIFEST, {}, facts, {"a/one": ["secret finding title"]})
    text = mt.report(MANIFEST, p, "2026-01-01")
    assert "secret finding title" not in text and "1 issue(s) to file" in text and "skipped" in text


def test_maintainer_cli_validates_manifest(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["maintainer", "validate"]) == 3
    (tmp_path / "docs" / "maintainer").mkdir(parents=True)
    (tmp_path / mt.MANIFEST).write_text("repos:\n  a/one:\n    profile: library\n    visibility: public\n    max_open_prs: 2\n", encoding="utf-8")
    assert main(["maintainer", "validate"]) == 0


# ---- agent memory (DEV-252) ----
def test_detects_duplicates_conflicts_and_stale():
    text = "- Always run tests first\n- always run tests first\n- Never run tests first\n- [2020-01-01] old fact\n- fresh\n"
    items = am.entries(text)
    assert am.find_duplicates(items) and am.find_conflicts(items)
    assert am.find_stale(items, datetime.date(2026, 1, 1))
    kinds = {p["kind"] for p in am.lint(text, "m", 10, datetime.date(2026, 1, 1))}
    assert {"duplicate", "conflict", "stale", "size"} <= kinds


def test_curation_is_a_proposal_and_never_resolves_conflicts(tmp_path):
    am.write_layer(tmp_path, "dev", "memory", "- Always run tests first\n- always run tests first\n- Never run tests first\n- [2020-01-01] old\n")
    before = (tmp_path / ".agtoosa/agents/dev/memory.md").read_text(encoding="utf-8")
    res = am.write_proposal(tmp_path, "dev", datetime.date(2026, 1, 1))
    assert (tmp_path / ".agtoosa/agents/dev/memory.md").read_text(encoding="utf-8") == before
    assert res["conflicts"] and "old" not in res["proposed"] and (tmp_path / ".agtoosa/agents/dev/memory.proposal.diff").is_file()
    am.apply_proposal(tmp_path, "dev")
    assert "old" not in (tmp_path / ".agtoosa/agents/dev/memory.md").read_text(encoding="utf-8")


def test_layer_permissions(tmp_path, monkeypatch):
    monkeypatch.setattr(approvals, "caller_identity", lambda: approvals.AGENT)
    with pytest.raises(am.MemoryError_):
        am.write_layer(tmp_path, "dev", "soul", "x")
    with pytest.raises(am.MemoryError_):
        am.write_layer(tmp_path, "dev", "persona", "x")
    am.write_layer(tmp_path, "dev", "memory", "- a fact\n")
    am.write_layer(tmp_path, "dev", "memory", "- another\n", append=True)
    assert (tmp_path / ".agtoosa/agents/dev/memory.md").read_text(encoding="utf-8") == f"- a fact\n- another [{datetime.date.today().isoformat()}]\n"
    with pytest.raises(am.MemoryError_):
        am.apply_proposal(tmp_path, "dev")
    with pytest.raises(am.MemoryError_):
        am.layer_path(tmp_path, "../evil", "memory")


def test_hook_guard_protects_soul_and_persona(tmp_path):
    from agtoosa.workflow import hook_guard as hg
    assert hg.PROTECTED_MENTION.search("echo x > .agtoosa/agents/dev/soul.md")
    assert hg.PROTECTED_MENTION.search("cat y >> .agtoosa/agents/qa/persona.md")
    assert not hg.PROTECTED_MENTION.search("cat .agtoosa/agents/dev/memory.md")
