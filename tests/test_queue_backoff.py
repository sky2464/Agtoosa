import datetime
import json

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import run_queue as rq


NOW = datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc)


@pytest.mark.parametrize("hint", [
    "in 0 seconds", "in -5 minutes", "in 999999999999999999 hours",
    "in " + "9" * 5000 + " seconds", "at 25:61", "at 9:7", "at 13pm",
], ids=["zero", "negative", "overflow", "long", "invalid", "minutes", "meridiem"])
def test_invalid_reset_uses_positive_default(tmp_path, hint):  # DEV-369 AC-1
    rq.enqueue(tmp_path, ["job"])
    item, = rq.claim(tmp_path, NOW)
    rq.finish(tmp_path, item["id"], 1, "rate limit resets " + hint, NOW,
              pause_minutes=0, claim_id=item["claim_id"])
    assert rq.claim(tmp_path, NOW) == []
    reset = NOW + datetime.timedelta(minutes=rq.DEFAULT_PAUSE_MINUTES)
    assert rq.status(tmp_path, NOW)["paused_until"] == reset.isoformat()
    assert len(rq.claim(tmp_path, reset)) == 1


def test_parallel_limits_keep_longest_pause(tmp_path):  # DEV-369 AC-2
    rq.set_concurrency(tmp_path, 2)
    for name in ("a", "b", "c"):
        rq.enqueue(tmp_path, [name])
    first, second = rq.claim(tmp_path, NOW)
    assert rq.claim(tmp_path, NOW) == []
    for job, delay in ((first, 9), (second, 1)):
        saved = rq.finish(tmp_path, job["id"], 1, f"429 resets in {delay} seconds",
                          NOW, claim_id=job["claim_id"])
        assert saved["attempts"] == 0 and saved["limit_hits"] == 1
    assert rq.claim(tmp_path, NOW + datetime.timedelta(seconds=8)) == []
    assert len(rq.claim(tmp_path, NOW + datetime.timedelta(seconds=9))) == 2


def test_cli_zero_reset_then_resume(tmp_path, monkeypatch, capsys):  # DEV-369 AC-3
    from agtoosa.cli import ops_cmds

    now = NOW
    monkeypatch.setattr(rq, "_now", lambda: now)
    results = iter([{"exit_code": 1, "output": "429 resets in 0 seconds"}, {"exit_code": 0}])
    monkeypatch.setattr(ops_cmds, "_execute", lambda item, root: next(results))
    rq.enqueue(tmp_path, ["job"])

    def run():
        assert main(["-C", str(tmp_path), "queue", "run", "--json"]) == 0
        return json.loads(capsys.readouterr().out)

    summary = run()
    assert summary["paused"] and summary["attempts"] == 1
    assert run()["attempts"] == 0
    now = datetime.datetime.fromisoformat(summary["paused_until"])
    assert run()["done"] == 1


def test_limits_rotate_fifo_and_exhaust_independently(tmp_path):  # DEV-369 AC-2
    for name in ("a", "b"):
        rq.enqueue(tmp_path, [name])
    calls = []

    def execute(job):
        calls.append(job["name"])
        return {"exit_code": 7, "output": "429 resets in 1 second"}

    for tick in range(2 * rq.MAX_LIMIT_HITS):
        now = NOW + datetime.timedelta(seconds=tick)
        summary = rq.drain(tmp_path, execute, lambda: now)
        assert summary["attempts"] == 1 and summary["paused"]
        assert summary["failed"] == int(tick >= 2 * (rq.MAX_LIMIT_HITS - 1))
    assert calls == ["a", "b"] * rq.MAX_LIMIT_HITS
    assert not rq.claim(tmp_path, NOW + datetime.timedelta(days=1))
    for item in rq.status(tmp_path)["items"]:
        assert item["state"] == "failed" and item["exit_code"] == 7
        assert item["attempts"] == 0 and item["limit_hits"] == rq.MAX_LIMIT_HITS


def test_retry_precedes_new_arrivals_without_losing_attempts(tmp_path):  # DEV-369 AC-2
    rq.enqueue(tmp_path, ["first"])
    for message in ("ordinary failure", "429 resets in 1 second"):
        job, = rq.claim(tmp_path, NOW)
        rq.finish(tmp_path, job["id"], 1, message, NOW, claim_id=job["claim_id"])
    rq.enqueue(tmp_path, ["late"])
    later = NOW + datetime.timedelta(seconds=1)
    retry, = rq.claim(tmp_path, later)
    assert retry["name"] == "first"
    saved = rq.finish(tmp_path, retry["id"], 0, now=later, claim_id=retry["claim_id"])
    assert saved["attempts"] == 2 and saved["limit_hits"] == 1
