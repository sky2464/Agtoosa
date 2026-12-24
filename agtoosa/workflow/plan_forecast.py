"""Seeded finish forecast from past estimate-to-actual ratios (DEV-288 AC-4, AC-5).

The forecast resamples the actual/estimate ratio of finished stories over the remaining
dependency graph with ``random.Random(seed)``. It reports the 50 and 80 percent finish dates
with the sample size; with fewer than five usable finished stories it reports insufficient
history and only the deterministic schedule.
"""

from __future__ import annotations

import copy
import datetime
import math
import random
from typing import Any, Dict, List, Optional, Union

from agtoosa.workflow import planning as pl

MIN_SAMPLES = 5
DEFAULT_ROUNDS = 500
MAX_ROUNDS = 5000
DEFAULT_SEED = 42


def ratios(plan: Dict[str, Any]) -> List[float]:
    """Actual / estimate for every finished story that has both values."""
    found: List[float] = []
    for sid in sorted(plan.get("stories", {})):
        story = plan["stories"][sid]
        if story.get("status") != "done":
            continue
        estimate, actual = story.get("estimate"), story.get("actual")
        if estimate is None or actual is None:
            continue
        if isinstance(estimate, bool) or isinstance(actual, bool):
            continue
        try:
            est, act = float(estimate), float(actual)
        except (TypeError, ValueError):
            continue
        if est > 0 and act >= 0:
            found.append(act / est)
    return found


def _date(value: Union[datetime.date, str]) -> datetime.date:
    if isinstance(value, datetime.date):
        return value
    return pl._day(value, "start")


def _percentile(dates: List[datetime.date], fraction: float) -> datetime.date:
    ordered = sorted(dates)
    index = max(0, min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def _schedule_view(schedule: Dict[str, Any]) -> Dict[str, Any]:
    rows = {}
    for sid, row in schedule["rows"].items():
        if row["done"]:
            continue
        rows[sid] = {
            "start": row["start"].isoformat() if row["start"] else None,
            "finish": row["finish"].isoformat() if row["finish"] else None,
            "days": row["days"],
            "critical": row["critical"],
            "unestimated": row["unestimated"],
        }
    return {
        "finish": schedule["finish"].isoformat() if schedule["finish"] else None,
        "critical_path": list(schedule["critical_path"]),
        "rows": rows,
    }


def forecast(plan: Dict[str, Any], start: Optional[Union[datetime.date, str]] = None,
             seed: int = DEFAULT_SEED, rounds: int = DEFAULT_ROUNDS) -> Dict[str, Any]:
    """Forecast finish dates from the plan on or after ``start``."""
    start_day = _date(start or datetime.date.today())
    ratios_found = ratios(plan)
    deterministic = pl.schedule(plan, start_day)
    view = _schedule_view(deterministic)
    sample_size = len(ratios_found)
    base: Dict[str, Any] = {
        "seed": int(seed),
        "samples": sample_size,
        "sample_size": sample_size,
        "ratio_samples": ratios_found,
        "schedule_finish": view["finish"],
        "schedule": view,
        "critical_path": view["critical_path"],
    }
    if sample_size < MIN_SAMPLES:
        message = (f"insufficient history: {sample_size} finished stories have both an estimate "
                   f"and an actual (need at least {MIN_SAMPLES})")
        return {
            **base,
            "status": "insufficient_history",
            "insufficient_history": True,
            "rounds": 0,
            "p50": None,
            "p80": None,
            "finish_50": None,
            "finish_80": None,
            "message": message,
        }

    rounds = max(1, min(int(rounds or DEFAULT_ROUNDS), MAX_ROUNDS))
    rng = random.Random(int(seed))
    open_ids = [sid for sid, row in deterministic["rows"].items() if not row["done"]]
    if not open_ids:
        return {
            **base,
            "status": "ok",
            "insufficient_history": False,
            "rounds": rounds,
            "p50": view["finish"],
            "p80": view["finish"],
            "finish_50": view["finish"],
            "finish_80": view["finish"],
            "message": "no open stories to forecast",
        }
    base_days = {}
    for sid in open_ids:
        estimate = plan["stories"][sid].get("estimate")
        base_days[sid] = float(estimate) if estimate is not None else pl.DEFAULT_DAYS

    finishes: List[datetime.date] = []
    for _ in range(rounds):
        work = copy.deepcopy(plan)
        for sid in open_ids:
            work["stories"][sid]["estimate"] = base_days[sid] * rng.choice(ratios_found)
        finish = pl.schedule(work, start_day)["finish"]
        if finish is not None:
            finishes.append(finish)
    if not finishes:
        return {
            **base,
            "status": "insufficient_history",
            "insufficient_history": True,
            "rounds": rounds,
            "p50": None,
            "p80": None,
            "finish_50": None,
            "finish_80": None,
            "message": "insufficient history: the remaining graph has no finish date to forecast",
        }
    p50 = _percentile(finishes, 0.50)
    p80 = _percentile(finishes, 0.80)
    return {
        **base,
        "status": "ok",
        "insufficient_history": False,
        "rounds": rounds,
        "p50": p50.isoformat(),
        "p80": p80.isoformat(),
        "finish_50": p50.isoformat(),
        "finish_80": p80.isoformat(),
        "message": f"forecast from {sample_size} past estimate/actual samples",
    }
