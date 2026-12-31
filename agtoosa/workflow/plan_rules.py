"""Opt-in rules on plan events: a fixed set of triggers and actions, never shell (DEV-260)."""

import copy
import datetime
import json
import os
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.core.story_ids import story_number
from agtoosa.workflow import planning as pl

RULES = Path("docs") / "plan" / "rules.json"
LOG = Path("docs") / "plan" / "rules.log.jsonl"
SNAPSHOT = Path(".agtoosa") / "plan-rules-state.json"
EVENTS = ("status_changed", "task_added", "due_soon")
ACTIONS = ("set_status", "add_task", "notice")


def load_rules(root: Path) -> Dict[str, Any]:
    path = root / RULES
    if not path.is_file():
        return {"enabled": False, "rules": []}
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise pl.PlanError(f"{RULES} is damaged: {exc}") from exc
    errors = validate(doc)
    if errors:
        raise pl.PlanError(f"{RULES} is invalid: " + "; ".join(errors))
    return doc


def validate(doc: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    names = set()
    for i, r in enumerate(doc.get("rules", []), 1):
        name = r.get("name") or f"rule {i}"
        if name in names:
            errors.append(f"{name}: duplicate name")
        names.add(name)
        when, do = r.get("when", {}), r.get("do", {})
        if when.get("event") not in EVENTS:
            errors.append(f"{name}: event must be one of {', '.join(EVENTS)}")
        if do.get("action") not in ACTIONS:
            errors.append(f"{name}: action must be one of {', '.join(ACTIONS)} (no shell actions)")
        if do.get("action") == "set_status":
            if do.get("status") not in pl.STATUSES:
                errors.append(f"{name}: unknown status '{do.get('status')}'")
            if when.get("event") == "status_changed" and when.get("to") == do.get("status") and do.get("story", "$story") == "$story":
                errors.append(f"{name}: would trigger itself (sets the status it fires on)")
        if do.get("action") == "add_task" and when.get("event") == "task_added":
            errors.append(f"{name}: would trigger itself (adds a task when a task is added)")
    return errors


def events(old: Dict[str, Any], new: Dict[str, Any], today: datetime.date) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for sid, s in sorted(new["stories"].items()):
        before = old["stories"].get(sid)
        if before is None:
            out.append({"event": "task_added", "story": sid})
        elif before.get("status", "backlog") != s.get("status", "backlog"):
            out.append({"event": "status_changed", "story": sid, "to": s.get("status", "backlog")})
        if s.get("due") and s.get("status") != "done":
            left = (datetime.date.fromisoformat(s["due"]) - today).days
            out.append({"event": "due_soon", "story": sid, "left": left})
    return out


def _matches(rule: Dict[str, Any], ev: Dict[str, Any]) -> bool:
    w = rule["when"]
    if w["event"] != ev["event"]:
        return False
    if ev["event"] == "status_changed" and w.get("to") not in (None, ev["to"]):
        return False
    if ev["event"] == "due_soon":
        return 0 <= ev["left"] <= int(w.get("days", 3))
    return True


def run(root: Path, old: Dict[str, Any], new: Dict[str, Any], today: datetime.date, dry_run: bool = False) -> Dict[str, Any]:
    """One pass: events come only from the change between ``old`` and ``new``; actions never raise new events in the same pass."""
    cfg = load_rules(root)
    if not cfg.get("enabled"):
        return {"enabled": False, "results": [], "plan": new}
    plan = copy.deepcopy(new)
    results: List[Dict[str, Any]] = []
    fired = set()
    nums = [story_number(i) for i in plan["stories"]] or [0]
    next_id = max(nums) + 1
    for ev in events(old, new, today):
        for rule in cfg["rules"]:
            key = (rule.get("name"), ev["story"], ev["event"])
            if key in fired or not _matches(rule, ev):
                continue
            fired.add(key)
            do = rule["do"]
            target = ev["story"] if do.get("story", "$story") == "$story" else do["story"]
            if do["action"] == "set_status":
                if target in plan["stories"]:
                    plan["stories"][target]["status"] = do["status"]
                    res = f"{target} set to {do['status']}"
                else:
                    res = f"skipped: {target} does not exist"
            elif do["action"] == "add_task":
                sid = f"DEV-{next_id:03d}"
                next_id += 1
                plan["stories"][sid] = {"title": str(do.get("title", "Follow-up"))[:200], "status": "backlog"}
                if do.get("estimate") is not None:
                    plan["stories"][sid]["estimate"] = float(do["estimate"])
                res = f"added {sid}"
            else:
                res = "notice: " + str(do.get("text", ""))[:200].replace("$story", ev["story"])
            results.append({"rule": rule.get("name"), "trigger": ev, "result": res})
    if not dry_run and results:
        log = root / LOG
        log.parent.mkdir(parents=True, exist_ok=True)
        with log.open("a", encoding="utf-8") as fh:
            for r in results:
                fh.write(json.dumps({"at": today.isoformat(), **r}, sort_keys=True) + "\n")
    return {"enabled": True, "results": results, "plan": plan}


def load_snapshot(root: Path) -> Dict[str, Any]:
    path = root / SNAPSHOT
    try:
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        return {}


def save_snapshot(root: Path, plan: Dict[str, Any]) -> None:
    path = root / SNAPSHOT
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(pl.dump(plan), encoding="utf-8")
    os.replace(tmp, path)
