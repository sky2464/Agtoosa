"""Plan copilot: deterministic risk, optimization and insight suggestions with accept or ignore (DEV-205). No model, never edits the plan."""

import datetime
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import planning as pl

DECISIONS = Path(".agtoosa") / "plan-suggestions.json"


def _item(kind: str, story: str, text: str, evidence: str) -> Dict[str, Any]:
    ident = hashlib.sha256(f"{kind}|{story}|{text}".encode()).hexdigest()[:10]
    return {"id": ident, "kind": kind, "story": story, "text": text, "evidence": evidence}


def suggest(plan: Dict[str, Any], start: datetime.date) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    stories = plan["stories"]
    sch = pl.schedule(plan, start)
    for sid in sch["critical_path"]:
        r = sch["rows"][sid]
        if r["unestimated"]:
            out.append(_item("risk", sid, f"{sid} is on the critical path with no estimate", "critical path from dependencies"))
    for sid, r in sorted(sch["rows"].items()):
        due = stories[sid].get("due")
        if not r["done"] and due and r["finish"] > datetime.date.fromisoformat(due):
            out.append(_item("risk", sid, f"{sid} is scheduled to finish {r['finish']}, after its due date {due}", "schedule vs due"))
    if sch["finish"]:
        cap = pl.capacity(plan, start, sch["finish"])
        for name, c in cap["people"].items():
            if c["overloaded"]:
                out.append(_item("risk", "", f"{name} is overloaded: {c['load_days']} days of work in {c['available_days']} available", "capacity"))
    chain = sch["critical_path"]
    total = sum(sch["rows"][i]["days"] for i in chain)
    for sid in chain:
        if total and len(chain) > 1 and sch["rows"][sid]["days"] / total >= 0.5:
            out.append(_item("optimization", sid, f"{sid} is over half of the critical path; consider splitting it", "critical path share"))
    unassigned = [i for i, s in sorted(stories.items()) if s.get("status") in ("ready", "backlog") and not s.get("assignee")]
    if unassigned and plan.get("people"):
        out.append(_item("optimization", unassigned[0], f"{len(unassigned)} open stories have no assignee", "assignees"))
    err = pl.estimate_error(plan)
    if err["samples"] >= 3 and abs(err["bias_pct"]) >= 15:
        way = "under" if err["bias_pct"] > 0 else "over"
        out.append(_item("insight", "", f"Estimates run {way} by {abs(err['bias_pct'])}% on average over {err['samples']} finished stories", "estimate vs actual"))
    return out


def decisions(root: Path) -> Dict[str, str]:
    try:
        return json.loads((root / DECISIONS).read_text(encoding="utf-8")) if (root / DECISIONS).is_file() else {}
    except ValueError:
        return {}


def decide(root: Path, plan: Dict[str, Any], start: datetime.date, ident: str, verdict: str) -> Dict[str, Any]:
    if verdict not in ("accepted", "ignored"):
        raise pl.PlanError("verdict must be accepted or ignored")
    item = next((i for i in suggest(plan, start) if i["id"] == ident), None)
    if item is None:
        raise pl.PlanError(f"no current suggestion '{ident}'")
    data = decisions(root)
    data[ident] = verdict
    path = root / DECISIONS
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return item


def pending(root: Path, plan: Dict[str, Any], start: datetime.date) -> List[Dict[str, Any]]:
    done = decisions(root)
    return [dict(i, decision=done.get(i["id"])) for i in suggest(plan, start) if i["id"] not in done]


def next_unblocked(wanted: str, confirmed: Dict[str, List[str]], done: Any = (), suggested: Any = None,
                   priorities: Any = None, previous: str = "") -> Dict[str, Any]:
    """Whether ``wanted`` must wait, why, and what can be built now (DEV-417).

    Only ``confirmed`` prerequisites block; ``suggested`` ones are mentioned. A cycle, or two items both put
    first, is a question for the person and changes nothing. ``previous`` is the recommendation it replaces."""
    finished, chain, seen = set(done), [], []

    def walk(item: str, path: tuple) -> bool:
        if item in path:
            seen.extend(path[path.index(item):])
            return False
        for need in confirmed.get(item, []):
            if need not in finished:
                if not walk(need, path + (item,)):
                    return False
                if need not in chain:
                    chain.append(need)
        return True

    first = sorted(k for k, v in (priorities or {}).items() if v == 1 and k not in finished)
    hints = [f"{n} may help {wanted} (not confirmed)" for n in (suggested or {}).get(wanted, []) if n not in finished]
    base = {"wanted": wanted, "previous": previous, "suggestions": hints, "decision": ""}
    if not walk(wanted, ()):
        return {**base, "blocked": True, "next": "", "because": "", "decision": f"these wait on each other: {', '.join(seen)}; which comes first?"}
    if len(first) > 1:
        return {**base, "blocked": False, "next": "", "because": "", "decision": f"{' and '.join(first)} are both first; which one leads?"}
    if chain:
        return {**base, "blocked": True, "next": chain[0], "because": f"{wanted} needs {', then '.join(chain)} first"}
    return {**base, "blocked": False, "next": wanted, "because": f"{wanted} does not wait on anything"}
