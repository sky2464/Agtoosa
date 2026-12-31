"""Plan model: dependencies, scheduling, capacity, views, estimates, what-if (DEV-202, 203, 204, 258, 259).

Plan data lives in ``docs/plan/plan.json`` (human-editable, dependency-free). Everything here is deterministic and offline.
"""

import copy
import datetime
import json
import os
import re
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PLAN = Path("docs") / "plan" / "plan.json"
STATUSES = ("backlog", "ready", "in_progress", "blocked", "done")
ID = re.compile(r"^DEV-\d{3,}[a-z]?$")
DEFAULT_DAYS = 1.0


class PlanError(ValueError):
    pass


def empty() -> Dict[str, Any]:
    return {"version": 1, "holidays": [], "people": {}, "stories": {}}


def _day(value: Any, what: str) -> datetime.date:
    try:
        return datetime.date.fromisoformat(str(value))
    except ValueError as exc:
        raise PlanError(f"{what}: '{value}' is not a date (YYYY-MM-DD)") from exc


def validate(plan: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    stories = plan.get("stories")
    if not isinstance(stories, dict):
        return ["stories must be an object"]
    for sid, s in stories.items():
        if not ID.match(sid):
            errors.append(f"{sid}: story ids look like DEV-123")
        if not isinstance(s, dict):
            errors.append(f"{sid}: must be an object")
            continue
        if s.get("status", "backlog") not in STATUSES:
            errors.append(f"{sid}: status must be one of {', '.join(STATUSES)}")
        for key in ("estimate", "actual"):
            v = s.get(key)
            if v is not None and (not isinstance(v, (int, float)) or isinstance(v, bool) or v < 0):
                errors.append(f"{sid}: {key} must be a non-negative number of days")
        for dep in s.get("depends_on", []):
            if dep not in stories:
                errors.append(f"{sid}: depends on unknown story {dep}")
        if s.get("assignee") and s["assignee"] not in plan.get("people", {}):
            errors.append(f"{sid}: assignee '{s['assignee']}' is not in people")
        for key in ("due", "start"):
            if s.get(key):
                try:
                    _day(s[key], f"{sid}.{key}")
                except PlanError as exc:
                    errors.append(str(exc))
    return errors


def load(root: Path) -> Dict[str, Any]:
    path = root / PLAN
    if not path.is_file():
        return empty()
    try:
        plan = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise PlanError(f"{PLAN} is damaged: {exc}") from exc
    for k, v in empty().items():
        plan.setdefault(k, v)
    errors = validate(plan)
    if errors:
        raise PlanError(f"{PLAN} is invalid: " + "; ".join(errors[:5]))
    return plan


def dump(plan: Dict[str, Any]) -> str:
    return json.dumps(plan, indent=2, sort_keys=True) + "\n"


def save(root: Path, plan: Dict[str, Any]) -> Path:
    errors = validate(plan)
    if errors:
        raise PlanError("; ".join(errors[:5]))
    path = root / PLAN
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(dump(plan), encoding="utf-8")
    os.replace(tmp, path)
    return path


# ---- calendar -----------------------------------------------------------------------------------

def is_workday(day: datetime.date, plan: Dict[str, Any]) -> bool:
    return day.weekday() < 5 and day.isoformat() not in set(plan.get("holidays", []))


def add_workdays(start: datetime.date, days: float, plan: Dict[str, Any]) -> datetime.date:
    """First day on which work that begins on ``start`` and takes ``days`` working days is finished (inclusive end day)."""
    left = max(int(-(-days // 1)), 1)
    cur = start
    while not is_workday(cur, plan):
        cur += datetime.timedelta(days=1)
    while left > 1:
        cur += datetime.timedelta(days=1)
        if is_workday(cur, plan):
            left -= 1
    return cur


def next_workday(day: datetime.date, plan: Dict[str, Any]) -> datetime.date:
    cur = day + datetime.timedelta(days=1)
    while not is_workday(cur, plan):
        cur += datetime.timedelta(days=1)
    return cur


def workdays_between(plan: Dict[str, Any], first: datetime.date, last: datetime.date) -> int:
    """Inclusive count of working days between two dates, at least one."""
    count, cur = 0, first
    while cur <= last:
        count += 1 if is_workday(cur, plan) else 0
        cur += datetime.timedelta(days=1)
    return max(count, 1)


# ---- dependencies, schedule, critical path ------------------------------------------------------

def order(plan: Dict[str, Any]) -> List[str]:
    """Topological order, stable by id. Raises PlanError naming the cycle.

    A finished story waits for nothing, so its dependencies no longer order anything and cannot form a cycle.
    """
    stories = plan["stories"]
    state: Dict[str, int] = {}
    out: List[str] = []

    def visit(sid: str, path: List[str]) -> None:
        if state.get(sid) == 2:
            return
        if state.get(sid) == 1:
            cyc = path[path.index(sid):] + [sid]
            raise PlanError("dependency cycle: " + " -> ".join(cyc))
        state[sid] = 1
        waits_for = [] if stories[sid].get("status") == "done" else stories[sid].get("depends_on", [])
        for dep in sorted(waits_for):
            visit(dep, path + [sid])
        state[sid] = 2
        out.append(sid)

    for sid in sorted(stories):
        visit(sid, [])
    return out


def schedule(plan: Dict[str, Any], start: datetime.date) -> Dict[str, Any]:
    """Earliest start and finish per open story (done stories are treated as already finished)."""
    stories = plan["stories"]
    rows: Dict[str, Dict[str, Any]] = {}
    for sid in order(plan):
        s = stories[sid]
        if s.get("status") == "done":
            rows[sid] = {"start": None, "finish": None, "days": 0.0, "done": True, "unestimated": False, "critical": False}
            continue
        est = s.get("estimate")
        days = float(est) if est is not None else DEFAULT_DAYS
        begin = _day(s["start"], sid) if s.get("start") else start
        for dep in s.get("depends_on", []):
            d = rows[dep]
            if not d["done"]:
                begin = max(begin, next_workday(d["finish"], plan))
        finish = add_workdays(begin, days, plan) if days > 0 else begin
        rows[sid] = {"start": begin, "finish": finish, "days": days, "done": False, "unestimated": est is None, "critical": False}
    open_ids = [i for i, r in rows.items() if not r["done"]]
    chain: List[str] = []
    if open_ids:
        end = max(open_ids, key=lambda i: (rows[i]["finish"], i))
        cur: Optional[str] = end
        while cur:
            chain.append(cur)
            deps = [d for d in stories[cur].get("depends_on", []) if not rows[d]["done"]]
            nxt = [d for d in deps if next_workday(rows[d]["finish"], plan) >= rows[cur]["start"] or rows[d]["finish"] >= rows[cur]["start"]]
            cur = max(nxt, key=lambda d: (rows[d]["finish"], d)) if nxt else None
        chain.reverse()
    for sid in chain:
        rows[sid]["critical"] = True
    return {"rows": rows, "critical_path": chain, "finish": max((rows[i]["finish"] for i in open_ids), default=None)}


# ---- capacity -----------------------------------------------------------------------------------

def capacity(plan: Dict[str, Any], start: datetime.date, end: datetime.date) -> Dict[str, Any]:
    if end < start:
        raise PlanError("the end date is before the start date")
    people = plan.get("people", {})
    result: Dict[str, Any] = {}
    for name, p in sorted(people.items()):
        per_week = float(p.get("days_per_week", 5))
        off = set(p.get("off", []))
        avail, cur = 0.0, start
        while cur <= end:
            if is_workday(cur, plan) and cur.isoformat() not in off:
                avail += per_week / 5.0
            cur += datetime.timedelta(days=1)
        load, unest = 0.0, []
        for sid, s in plan["stories"].items():
            if s.get("assignee") != name or s.get("status") == "done":
                continue
            due = _day(s["due"], sid) if s.get("due") else None
            if due is not None and not (start <= due <= end):
                continue
            if s.get("estimate") is None:
                unest.append(sid)
            else:
                load += float(s["estimate"])
        result[name] = {"available_days": round(avail, 2), "load_days": round(load, 2),
                        "utilization": round(load / avail, 2) if avail else None,
                        "overloaded": load > avail, "unestimated": unest}
    return {"start": start.isoformat(), "end": end.isoformat(), "people": result}


# ---- views --------------------------------------------------------------------------------------

def _label(sid: str, s: Dict[str, Any]) -> str:
    return f"{sid} {s.get('title', '')}".strip()


def view(plan: Dict[str, Any], kind: str, start: Optional[datetime.date] = None) -> str:
    stories = plan["stories"]
    if kind == "list":
        lines = ["| Story | Status | Assignee | Estimate | Due |", "|---|---|---|---|---|"]
        for sid in sorted(stories):
            s = stories[sid]
            lines.append(f"| {_label(sid, s)} | {s.get('status', 'backlog')} | {s.get('assignee', '')} | {s.get('estimate', '')} | {s.get('due', '')} |")
        return "\n".join(lines) + "\n"
    if kind == "board":
        out = []
        for st in STATUSES:
            ids = [i for i in sorted(stories) if stories[i].get("status", "backlog") == st]
            out.append(f"## {st} ({len(ids)})")
            out += [f"- {_label(i, stories[i])}" for i in ids]
            out.append("")
        return "\n".join(out)
    if kind == "timeline":
        sch = schedule(plan, start or datetime.date.today())
        rows = [(i, r) for i, r in sch["rows"].items() if not r["done"]]
        if not rows:
            return "Nothing left to schedule.\n"
        first = min(r["start"] for _, r in rows)
        lines = [f"Timeline from {first.isoformat()} (one column per calendar day, * = critical path)"]
        for sid, r in sorted(rows, key=lambda x: (x[1]["start"], x[0])):
            off = (r["start"] - first).days
            width = (r["finish"] - r["start"]).days + 1
            lines.append(f"{sid:<9}{' ' * off}{'#' * width}{' *' if r['critical'] else ''} {r['start']}..{r['finish']}")
        return "\n".join(lines) + "\n"
    if kind == "portfolio":
        by: Dict[str, Dict[str, int]] = {"status": defaultdict(int), "assignee": defaultdict(int), "tag": defaultdict(int)}
        est = 0.0
        for s in stories.values():
            by["status"][s.get("status", "backlog")] += 1
            by["assignee"][s.get("assignee") or "unassigned"] += 1
            for t in s.get("tags", []) or ["untagged"]:
                by["tag"][t] += 1
            if s.get("status") != "done" and s.get("estimate") is not None:
                est += float(s["estimate"])
        out = [f"Stories: {len(stories)}; open estimate: {est:g} days"]
        for k, d in by.items():
            out.append(f"{k}: " + ", ".join(f"{n} {c}" for n, c in sorted(d.items())))
        return "\n".join(out) + "\n"
    raise PlanError("view must be board, list, timeline or portfolio")


# ---- estimates and actuals (DEV-258) ------------------------------------------------------------

def _words(s: Dict[str, Any]) -> set:
    return {w for w in re.findall(r"[a-z]{3,}", str(s.get("title", "")).lower())} | {"#" + t for t in s.get("tags", [])}


def suggest_estimate(plan: Dict[str, Any], sid: str, k: int = 3, min_samples: int = 2) -> Dict[str, Any]:
    story = plan["stories"].get(sid)
    if story is None:
        raise PlanError(f"unknown story {sid}")
    mine = _words(story)
    scored: List[Tuple[float, str]] = []
    for oid, o in plan["stories"].items():
        if oid == sid or o.get("status") != "done" or o.get("actual") is None:
            continue
        theirs = _words(o)
        union = mine | theirs
        sim = len(mine & theirs) / len(union) if union else 0.0
        if sim > 0:
            scored.append((sim, oid))
    scored.sort(key=lambda x: (-x[0], x[1]))
    used = [oid for _, oid in scored[:k]]
    if len(used) < min_samples:
        return {"story": sid, "suggestion": None, "sources": used, "reason": f"too few similar finished tasks ({len(used)}, need {min_samples})"}
    value = statistics.median(plan["stories"][o]["actual"] for o in used)
    return {"story": sid, "suggestion": value, "sources": used, "reason": f"median actual of {len(used)} similar finished tasks"}


def estimate_error(plan: Dict[str, Any]) -> Dict[str, Any]:
    rows = []
    for sid, s in sorted(plan["stories"].items()):
        if s.get("status") == "done" and s.get("estimate") and s.get("actual") is not None:
            rows.append({"story": sid, "estimate": s["estimate"], "actual": s["actual"], "error_pct": round((s["actual"] - s["estimate"]) / s["estimate"] * 100, 1)})
    mean = round(statistics.fmean(abs(r["error_pct"]) for r in rows), 1) if rows else None
    bias = round(statistics.fmean(r["error_pct"] for r in rows), 1) if rows else None
    return {"samples": len(rows), "mean_abs_error_pct": mean, "bias_pct": bias, "rows": rows}


# ---- what-if (DEV-259) --------------------------------------------------------------------------

def parse_change(text: str) -> Dict[str, Any]:
    m = re.fullmatch(r"(DEV-\d{3,}[a-z]?)=(\d+(?:\.\d+)?)d?", text)
    if m:
        return {"kind": "slip", "story": m.group(1), "days": float(m.group(2))}
    raise PlanError(f"cannot read '{text}'; use DEV-123=5d")


def what_if(plan: Dict[str, Any], start: datetime.date, slips: Optional[List[str]] = None, drops: Optional[List[str]] = None,
            adds: Optional[List[str]] = None) -> Dict[str, Any]:
    """Compare before and after for changes applied to a copy. The input plan is never modified."""
    after = copy.deepcopy(plan)
    st = after["stories"]
    for text in slips or []:
        ch = parse_change(text)
        if ch["story"] not in st:
            raise PlanError(f"unknown story {ch['story']}")
        st[ch["story"]]["estimate"] = float(st[ch["story"]].get("estimate") or DEFAULT_DAYS) + ch["days"]
    for sid in drops or []:
        if sid not in st:
            raise PlanError(f"unknown story {sid}")
        del st[sid]
        for s in st.values():
            s["depends_on"] = [d for d in s.get("depends_on", []) if d != sid]
    for text in adds or []:
        m = re.fullmatch(r"(DEV-\d{3,}[a-z]?)=(\d+(?:\.\d+)?)d?(?::(DEV-\d{3,}[a-z]?))?", text)
        if not m:
            raise PlanError(f"cannot read '{text}'; use DEV-123=3d or DEV-123=3d:DEV-100 (depends on)")
        if m.group(1) in st:
            raise PlanError(f"{m.group(1)} already exists")
        st[m.group(1)] = {"title": "(what-if)", "status": "ready", "estimate": float(m.group(2)), "depends_on": [m.group(3)] if m.group(3) else []}
    errors = validate(after)
    if errors:
        raise PlanError("; ".join(errors[:3]))
    b, a = schedule(plan, start), schedule(after, start)
    changed = []
    for sid, r in a["rows"].items():
        old = b["rows"].get(sid)
        if r["done"] or old is None or old["finish"] != r["finish"]:
            if not r["done"]:
                changed.append({"story": sid, "before": old["finish"].isoformat() if old else None, "after": r["finish"].isoformat()})
    horizon = (max(r["finish"] for r in a["rows"].values() if not r["done"]) if a["finish"] else start)
    cap = capacity(after, start, max(horizon, start))
    return {"changed": changed, "critical_path_before": b["critical_path"], "critical_path_after": a["critical_path"],
            "finish_before": b["finish"].isoformat() if b["finish"] else None, "finish_after": a["finish"].isoformat() if a["finish"] else None,
            "overloaded": sorted(n for n, p in cap["people"].items() if p["overloaded"])}
