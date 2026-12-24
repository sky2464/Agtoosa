"""Seeded finish forecast and insufficient-history behavior (DEV-288 AC-4, AC-5)."""

import datetime
import json

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import plan_forecast as pf
from agtoosa.workflow import planning as pl

MON = datetime.date(2026, 12, 21)


def story(est=None, actual=None, deps=(), status="ready"):
    s = {"title": "t", "status": status, "depends_on": list(deps)}
    if est is not None:
        s["estimate"] = est
    if actual is not None:
        s["actual"] = actual
    return s


def finished(n):
    return {f"DEV-{i:03d}": story(est=2 + (i % 3), actual=1 + (i % 5), status="done") for i in range(1, n + 1)}


def planned(tmp_path, done=6, open_stories=None):
    plan = pl.empty()
    plan["stories"] = finished(done)
    plan["stories"].update(open_stories or {
        "DEV-101": story(est=3, deps=("DEV-001",)),
        "DEV-102": story(est=2, deps=("DEV-101",)),
    })
    pl.save(tmp_path, plan)
    return plan


def test_forecast_reports_fifty_and_eighty_percent_with_sample_size(tmp_path):
    plan = planned(tmp_path)
    res = pf.forecast(plan, MON, seed=7, rounds=200)
    assert res["status"] == "ok" and not res["insufficient_history"]
    assert res["samples"] == res["sample_size"] == 6 and res["rounds"] == 200
    p50 = datetime.date.fromisoformat(res["p50"])
    p80 = datetime.date.fromisoformat(res["p80"])
    assert p50 <= p80 and p50 >= MON
    assert res["finish_50"] == res["p50"] and res["finish_80"] == res["p80"]
    assert res["schedule_finish"] == pl.schedule(plan, MON)["finish"].isoformat()


def test_same_seed_returns_same_dates(tmp_path):
    plan = planned(tmp_path)
    a = pf.forecast(plan, MON, seed=11, rounds=250)
    b = pf.forecast(plan, MON, seed=11, rounds=250)
    assert (a["p50"], a["p80"]) == (b["p50"], b["p80"])


def test_fewer_than_five_finished_samples_is_insufficient_history(tmp_path):
    plan = planned(tmp_path, done=4)
    res = pf.forecast(plan, MON, seed=3, rounds=100)
    assert res["status"] == "insufficient_history" and res["insufficient_history"]
    assert res["samples"] == res["sample_size"] == 4
    assert res["p50"] is None and res["p80"] is None and res["finish_50"] is None and res["finish_80"] is None
    assert "insufficient history" in res["message"].lower()
    assert res["schedule_finish"] == pl.schedule(plan, MON)["finish"].isoformat()
    assert res["schedule"]["rows"]


def test_only_finished_stories_with_both_estimate_and_actual_count(tmp_path):
    plan = pl.empty()
    plan["stories"] = {
        **finished(4),
        "DEV-050": story(est=2, status="done"),
        "DEV-051": story(est=3, actual=4, status="ready"),
        "DEV-052": story(est=0, actual=1, status="done"),
        "DEV-101": story(est=1),
    }
    pl.save(tmp_path, plan)
    res = pf.forecast(plan, MON, seed=5, rounds=20)
    assert res["samples"] == 4 and res["insufficient_history"]


def test_no_open_stories_returns_schedule_finish_and_rounds_are_capped(tmp_path):
    plan = pl.empty()
    plan["stories"] = finished(5)
    res = pf.forecast(plan, MON, seed=2, rounds=999999)
    assert res["status"] == "ok" and res["rounds"] == pf.MAX_ROUNDS
    assert res["p50"] is None and res["p80"] is None and res["schedule_finish"] is None


def test_cli_forecast_json_and_text_are_repeatable(tmp_path, capsys):
    planned(tmp_path)
    args = ["-C", str(tmp_path), "plan", "forecast", "--start", "2026-12-21", "--seed", "7", "--rounds", "150"]
    assert main(args + ["--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["sample_size"] == 6 and data["p50"] and data["p80"]
    assert main(args) == 0
    out = capsys.readouterr().out
    assert "50%" in out and "80%" in out and "sample size 6" in out and "seed 7" in out
    assert data["p50"] in out and data["p80"] in out


def test_cli_forecast_insufficient_history_shows_existing_schedule(tmp_path, capsys):
    plan = planned(tmp_path, done=4)
    finish = pl.schedule(plan, MON)["finish"].isoformat()
    assert main(["-C", str(tmp_path), "plan", "forecast", "--start", "2026-12-21"]) == 0
    out = capsys.readouterr().out
    assert "insufficient history" in out.lower() and finish in out
    assert "50%" not in out
    assert main(["-C", str(tmp_path), "plan", "forecast", "--start", "2026-12-21", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["insufficient_history"] is True and data["samples"] == 4
