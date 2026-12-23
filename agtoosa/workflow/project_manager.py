"""Agentic project manager: keep the plan true from git, PR and CI events (DEV-280).

Everything here is a deterministic planner over data passed in (the plan, normalized events, limits).
Reading events from git or GitHub and posting results stays with the caller (CLI, maintainer routine, GitHub Action).

* ``reconcile`` turns events into plan changes, each naming the event it came from. ``apply_changes`` writes them
  in memory only; ``undo_changes`` reverses a run and refuses to overwrite a field a person edited since.
* ``digest`` lists blocked, stale, over-estimate and dependency-slip work for a daily or weekly report.
* ``run_action`` runs the action list: drafts are automatic and file-based; creating issues, merging, tagging and publishing
  never run here. They stop at a decision card unless a person approved them, and even then they are only handed to the scheduler.
* Every run and action is logged to the evidence ledger, and usage limits and circuit breakers stop all writes.
"""

import copy
import datetime
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from agtoosa.core import evidence as ev
from agtoosa.workflow import planning as pl
from agtoosa.workflow import tracker as trk

STORY = re.compile(r"\bDEV-\d{3,}\b")
PM_DIR = Path(".agtoosa") / "project-manager"
LEDGER_STORY = "PROJECT-MANAGER"
AUTOMATIC_ACTIONS = ("propose_next", "draft_spec", "draft_issue", "draft_pr_description")
GATED_ACTIONS = ("create_issue", "merge", "tag", "publish")
STALE_DAYS = 7
MAX_CHANGES = 25
TRACKED = ("status", "start", "actual", "estimate", "blocked_reason")


class ProjectManagerError(ValueError):
    pass


def _day(value: Any) -> Optional[datetime.date]:
    if not value:
        return None
    try:
        return datetime.date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _stories_in(*texts: Any) -> List[str]:
    return sorted({m for t in texts for m in STORY.findall(str(t or ""))})


def _workdays(plan: Dict[str, Any], first: datetime.date, last: datetime.date) -> int:
    n, cur = 0, first
    while cur <= last:
        n += 1 if pl.is_workday(cur, plan) else 0
        cur += datetime.timedelta(days=1)
    return max(n, 1)


# ---- events -------------------------------------------------------------------------------------

def git_events(root: Path, days: int = 30) -> Dict[str, Any]:
    """Recent commits as events (subject line and date only)."""
    try:
        p = subprocess.run(["git", "-C", str(root), "log", f"--since={int(days)}.days", "--format=%h%x09%cs%x09%s"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return {"commits": []}
    commits = []
    for line in (p.stdout if p.returncode == 0 else "").splitlines():
        sha, _, rest = line.partition("\t")
        date, _, subject = rest.partition("\t")
        commits.append({"sha": sha, "date": date, "message": subject})
    return {"commits": commits}


def normalize_github(pulls: List[Dict[str, Any]], runs: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    """Turn ``gh api`` pulls and workflow runs into the event shape ``reconcile`` reads."""
    prs, ci = [], []
    for p in pulls or []:
        state = "merged" if p.get("merged_at") else str(p.get("state", "open"))
        prs.append({"number": p.get("number"), "title": p.get("title", ""), "branch": (p.get("head") or {}).get("ref", ""),
                    "state": state, "draft": bool(p.get("draft")), "created": p.get("created_at"),
                    "merged": p.get("merged_at"), "updated": p.get("updated_at")})
    for r in runs or []:
        outcome = r.get("conclusion") or "pending"
        ci.append({"name": r.get("name", ""), "state": "success" if outcome == "success" else "pending" if outcome == "pending" else "failure",
                   "branch": r.get("head_branch", ""), "prs": [x.get("number") for x in r.get("pull_requests", [])], "date": r.get("updated_at")})
    return {"prs": prs, "ci": ci}


def _gather(events: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """story -> {merged: [(date, source)], open: [..], touched: [(date, source)], ci: (date, state, source)}"""
    out: Dict[str, Dict[str, Any]] = {}

    def slot(sid: str) -> Dict[str, Any]:
        return out.setdefault(sid, {"merged": [], "open": [], "touched": [], "ci": None})

    pr_stories: Dict[Any, List[str]] = {}
    for pr in events.get("prs", []):
        ids = _stories_in(pr.get("title"), pr.get("branch"))
        pr_stories[pr.get("number")] = ids
        state, label = pr.get("state"), f"PR #{pr.get('number')}"
        for sid in ids:
            if state == "merged" and _day(pr.get("merged")):
                slot(sid)["merged"].append((_day(pr["merged"]), f"{label} merged {pr['merged'][:10]}"))
            elif state == "open":
                d = _day(pr.get("updated")) or _day(pr.get("created"))
                slot(sid)["open"].append((d, f"{label} open" + (" (draft)" if pr.get("draft") else "")))
            first = _day(pr.get("created"))
            if first:
                slot(sid)["touched"].append((first, f"{label} opened {first.isoformat()}"))
    for c in events.get("commits", []):
        d = _day(c.get("date"))
        for sid in _stories_in(str(c.get("message", "")).splitlines()[0] if c.get("message") else ""):
            if d:
                slot(sid)["touched"].append((d, f"commit {c.get('sha', '')[:8]} on {d.isoformat()}"))
    for run in events.get("ci", []):
        d = _day(run.get("date")) or datetime.date.min
        ids = set(_stories_in(run.get("story"), run.get("branch"), run.get("name")))
        for n in run.get("prs", []) or []:
            ids.update(pr_stories.get(n, []))
        for sid in sorted(ids):
            cur = slot(sid)["ci"]
            if cur is None or d >= cur[0]:
                slot(sid)["ci"] = (d, run.get("state"), f"CI {run.get('name') or 'run'} {run.get('state')} {d.isoformat() if d != datetime.date.min else ''}".strip())
    return out


def activity(events: Dict[str, Any]) -> Dict[str, datetime.date]:
    """Latest event date per story."""
    last: Dict[str, datetime.date] = {}
    for sid, g in _gather(events).items():
        dates = [d for d, _ in g["touched"] + g["open"] + g["merged"] if d]
        if dates:
            last[sid] = max(dates)
    return last


# ---- reconcile ----------------------------------------------------------------------------------

def reconcile(plan: Dict[str, Any], events: Dict[str, Any]) -> Dict[str, Any]:
    """Changes that make the plan match the events. Idempotent: reconciling the result again gives nothing."""
    work = copy.deepcopy(plan)
    stories, changes = work["stories"], []
    gathered = _gather(events)
    unknown = sorted(s for s in gathered if s not in stories)

    def change(sid: str, key: str, new: Any, source: str) -> None:
        old = stories[sid].get(key)
        if old == new:
            return
        changes.append({"story": sid, "field": key, "old": old, "new": new, "source": source})
        if new is None:
            stories[sid].pop(key, None)
        else:
            stories[sid][key] = new

    for sid in sorted(set(gathered) & set(stories)):
        g, s = gathered[sid], stories[sid]
        status = s.get("status", "backlog")
        first = min((d for d, _ in g["touched"]), default=None)
        if status != "done" and g["merged"]:
            when, source = max(g["merged"])
            begin = _day(s.get("start")) or first or when
            if not s.get("start"):
                change(sid, "start", begin.isoformat(), source)
            if s.get("actual") is None:
                change(sid, "actual", float(_workdays(work, begin, when)), source)
            change(sid, "status", "done", source)
            if s.get("blocked_reason"):
                change(sid, "blocked_reason", None, source)
            continue
        if status == "done":
            continue
        if g["open"] or g["touched"]:
            source = (g["open"] or g["touched"])[0][1]
            if status in ("backlog", "ready"):
                change(sid, "status", "in_progress", source)
                if not s.get("start") and first:
                    change(sid, "start", first.isoformat(), source)
                if s.get("estimate") is None:
                    sug = pl.suggest_estimate(work, sid)
                    if sug["suggestion"] is not None:
                        change(sid, "estimate", float(sug["suggestion"]), "estimate from " + ", ".join(sug["sources"]))
        if g["ci"]:
            _, state, source = g["ci"]
            now_status = s.get("status", "backlog")
            if state == "failure" and now_status == "in_progress":
                change(sid, "status", "blocked", source)
                change(sid, "blocked_reason", "ci", source)
            elif state == "success" and now_status == "blocked" and s.get("blocked_reason") == "ci":
                change(sid, "status", "in_progress", source)
                change(sid, "blocked_reason", None, source)
    return {"changes": changes, "unknown_stories": unknown, "plan": work}


def apply_changes(plan: Dict[str, Any], changes: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    out = copy.deepcopy(plan)
    for c in changes:
        story = out["stories"].get(c["story"])
        if story is None:
            continue
        if c["new"] is None:
            story.pop(c["field"], None)
        else:
            story[c["field"]] = c["new"]
    return out


def undo_changes(plan: Dict[str, Any], changes: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    """Reverse a run, newest first. A field a person changed since the run is left alone and listed."""
    out, skipped = copy.deepcopy(plan), []
    for c in reversed(list(changes)):
        story = out["stories"].get(c["story"])
        if story is None or story.get(c["field"]) != c["new"]:
            skipped.append(f"{c['story']}.{c['field']} was edited after the run")
            continue
        if c["old"] is None:
            story.pop(c["field"], None)
        else:
            story[c["field"]] = c["old"]
    return {"plan": out, "skipped": skipped}


# ---- digest -------------------------------------------------------------------------------------

def propose_next(plan: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """The first ready story (by dependency order) whose dependencies are all done."""
    stories = plan["stories"]
    for sid in pl.order(plan):
        s = stories[sid]
        if s.get("status") == "ready" and all(stories[d].get("status") == "done" for d in s.get("depends_on", [])):
            return {"story": sid, "title": s.get("title", ""), "reason": "ready, and every dependency is done"}
    return None


def digest(plan: Dict[str, Any], today: datetime.date, last_activity: Optional[Dict[str, datetime.date]] = None,
           changes: Optional[List[Dict[str, Any]]] = None, weekly: bool = False, stale_days: int = STALE_DAYS,
           needs_human: Optional[List[Dict[str, Any]]] = None) -> Dict[str, Any]:
    stories, last_activity = plan["stories"], last_activity or {}
    sched = pl.schedule(plan, today)["rows"]
    rep: Dict[str, Any] = {"date": today.isoformat(), "period": "weekly" if weekly else "daily", "blocked": [], "stale": [],
                           "over_estimate": [], "dependency_slip": [], "changes": changes or [], "next": propose_next(plan), "needs_human": []}
    for sid in sorted(stories):
        s = stories[sid]
        status = s.get("status", "backlog")
        if status == "done":
            continue
        open_deps = [d for d in s.get("depends_on", []) if stories[d].get("status") != "done"]
        if status == "blocked":
            rep["blocked"].append({"story": sid, "why": "ci failing" if s.get("blocked_reason") == "ci" else "marked blocked"})
        elif status == "in_progress" and open_deps:
            rep["dependency_slip"].append({"story": sid, "why": "started before " + ", ".join(open_deps) + " finished"})
        if status == "in_progress":
            seen = last_activity.get(sid) or _day(s.get("start"))
            if seen is None:
                rep["stale"].append({"story": sid, "why": "no activity recorded"})
            elif (today - seen).days > stale_days:
                rep["stale"].append({"story": sid, "why": f"no activity for {(today - seen).days} days (last {seen.isoformat()})"})
            begin = _day(s.get("start"))
            if begin and s.get("estimate") is not None:
                spent = _workdays(plan, begin, today)
                if spent > s["estimate"]:
                    rep["over_estimate"].append({"story": sid, "why": f"{spent} working days spent, estimate {s['estimate']:g}"})
        due, row = _day(s.get("due")), sched.get(sid)
        if due and row and row["finish"] and row["finish"] > due and not any(x["story"] == sid for x in rep["dependency_slip"]):
            rep["dependency_slip"].append({"story": sid, "why": f"scheduled to finish {row['finish'].isoformat()}, due {due.isoformat()}"})
    rep["needs_human"] = list(needs_human or [])
    return rep


def digest_markdown(rep: Dict[str, Any]) -> str:
    out = [f"# Project digest ({rep['period']}) {rep['date']}", ""]
    for key, title in (("blocked", "Blocked"), ("stale", "Stale"), ("over_estimate", "Over estimate"), ("dependency_slip", "Dependency slip")):
        out.append(f"## {title} ({len(rep[key])})")
        out += [f"- {i['story']}: {i['why']}" for i in rep[key]] or ["- none"]
        out.append("")
    if rep["changes"]:
        out.append(f"## Plan changes ({len(rep['changes'])})")
        out += [f"- {c['story']} {c['field']}: {c['old']} -> {c['new']} _(source: {c['source']})_" for c in rep["changes"]]
        out.append("")
    nxt = rep["next"]
    out.append("## Next story")
    out.append(f"- {nxt['story']} {nxt['title']} ({nxt['reason']})" if nxt else "- none ready")
    if rep["needs_human"]:
        out += ["", f"## Needs a person ({len(rep['needs_human'])})"]
        out += [f"- {p['action']} {p['target']}: {p['question']}" for p in rep["needs_human"]]
    return "\n".join(out) + "\n"


# ---- limits, ledger, gated actions --------------------------------------------------------------

def check_limits(changes: List[Dict[str, Any]], paused: bool = False, breaker_open: bool = False, max_changes: int = MAX_CHANGES) -> List[str]:
    """Reasons writes are refused: the usage-limit queue is paused, a repo circuit breaker is open, or the run changes too much."""
    reasons = []
    if paused:
        reasons.append("usage limit reached: the run queue is paused (DEV-249)")
    if breaker_open:
        reasons.append("circuit breaker open: too many open PRs (DEV-251)")
    if len(changes) > max_changes:
        reasons.append(f"{len(changes)} changes in one run exceeds the cap of {max_changes}; a person should look first")
    return reasons


def ledger_entry(root: Path, entry: Dict[str, Any], story: Optional[str] = None) -> None:
    """Append to the evidence ledger (never read as a criterion proof: it has no criterion)."""
    entry = dict(entry, kind="project_manager", at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    path = ev.ledger_path(root, story or LEDGER_STORY)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def run_reconcile(root: Path, plan: Dict[str, Any], events: Dict[str, Any], write: bool, paused: bool = False,
                  breaker_open: bool = False, max_changes: int = MAX_CHANGES) -> Dict[str, Any]:
    """Reconcile and, when allowed, save the plan with an undo record. Returns the result with ``written`` and ``refused``."""
    res = reconcile(plan, events)
    res["refused"] = check_limits(res["changes"], paused, breaker_open, max_changes) if res["changes"] else []
    res["written"] = False
    res["run_id"] = None
    if write and res["changes"] and not res["refused"]:
        pl.save(root, res["plan"])
        run_id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%f")
        undo = root / PM_DIR / "undo" / f"{run_id}.json"
        undo.parent.mkdir(parents=True, exist_ok=True)
        undo.write_text(json.dumps(res["changes"], indent=1, sort_keys=True) + "\n", encoding="utf-8")
        res["written"], res["run_id"] = True, run_id
        for c in res["changes"]:
            ledger_entry(root, {"action": "reconcile", "run": run_id, "field": c["field"], "old": c["old"], "new": c["new"], "source": c["source"]}, c["story"])
    elif write and res["refused"]:
        ledger_entry(root, {"action": "reconcile", "result": "refused", "reasons": res["refused"]})
    return res


def undo_run(root: Path, run_id: Optional[str] = None) -> Dict[str, Any]:
    folder = root / PM_DIR / "undo"
    files = sorted(folder.glob("*.json")) if folder.is_dir() else []
    if run_id:
        files = [f for f in files if f.stem == run_id]
    if not files:
        raise ProjectManagerError("no reconcile run to undo")
    target = files[-1]
    res = undo_changes(pl.load(root), json.loads(target.read_text(encoding="utf-8")))
    pl.save(root, res["plan"])
    target.unlink()
    ledger_entry(root, {"action": "undo", "run": target.stem, "skipped": res["skipped"]})
    return {"run_id": target.stem, "skipped": res["skipped"]}


def pending_cards(root: Path) -> List[Dict[str, Any]]:
    """Decision cards waiting for a person."""
    folder = root / PM_DIR / "pending"
    out = []
    for f in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            out.append(json.loads(f.read_text(encoding="utf-8")))
        except ValueError:
            continue
    return out


def _draft(plan: Dict[str, Any], root: Path, action: str, story: str) -> str:
    if action == "propose_next":
        nxt = propose_next(plan)
        return f"Next story: {nxt['story']} {nxt['title']} ({nxt['reason']})\n" if nxt else "No story is ready.\n"
    s = plan["stories"].get(story)
    if s is None:
        raise ProjectManagerError(f"unknown story {story}")
    spec = root / "docs" / "specs"
    spec_files = sorted(spec.glob(f"spec-{story}-*.md")) if spec.is_dir() else []
    if action == "draft_spec":
        if spec_files:
            raise ProjectManagerError(f"{story} already has a spec ({spec_files[0].name}); amend it instead")
        return (f"# {story}: {s.get('title', '')}\n\n> **Status:** Planned\n\n## 2. Acceptance Criteria\n\n- **AC-1**: (to be written by a person)\n\n"
                f"## 3. Tasks\n\n- [ ] **Task 1.1**: (to be written)\n\n## 4. Dependencies\n\n{', '.join(s.get('depends_on', [])) or 'None'}\n")
    if action == "draft_issue":
        p = trk.issue_payload({"id": story, "title": s.get("title", ""), "status": s.get("status", "backlog"), "acceptance": []})
        return f"{p['title']}\n\n{p['body']}\n"
    return (f"## {story}: {s.get('title', '')}\n\nStatus in plan: {s.get('status', 'backlog')}\n\n"
            f"Spec: {spec_files[0].name if spec_files else 'none'}\n")


def run_action(root: Path, plan: Dict[str, Any], action: str, target: str, approved_by_human: bool = False, paused: bool = False,
        breaker_open: bool = False) -> Dict[str, Any]:
    """Run one action from the list. Drafts are written under .agtoosa/project-manager/drafts and can be deleted to undo.

    Gated actions never run here: without a person's approval they become a decision card (a pending record); with it they
    are only reported as approved for the scheduler to carry out.
    """
    if action not in AUTOMATIC_ACTIONS + GATED_ACTIONS:
        raise ProjectManagerError(f"unknown action {action}; use one of {', '.join(AUTOMATIC_ACTIONS + GATED_ACTIONS)}")
    stopped = check_limits([], paused, breaker_open)
    if stopped:
        ledger_entry(root, {"action": action, "target": target, "result": "refused", "reasons": stopped}, target if STORY.fullmatch(target) else None)
        return {"action": action, "target": target, "status": "refused", "reasons": stopped}
    story = target if STORY.fullmatch(target) else None
    if action in AUTOMATIC_ACTIONS:
        text = _draft(plan, root, action, target)
        path = root / PM_DIR / "drafts" / f"{re.sub(r'[^A-Za-z0-9._-]', '_', target)}-{action}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        ledger_entry(root, {"action": action, "target": target, "result": "drafted", "file": str(path.relative_to(root))}, story)
        return {"action": action, "target": target, "status": "drafted", "file": str(path.relative_to(root))}
    card = {"action": action, "target": target, "question": f"Approve {action.replace('_', ' ')} for {target}?",
            "options": ["Approve", "Decline"]}
    pending_file = root / PM_DIR / "pending" / f"{action}-{re.sub(r'[^A-Za-z0-9._-]', '_', target)}.json"
    if approved_by_human:
        pending_file.unlink(missing_ok=True)
        ledger_entry(root, {"action": action, "target": target, "result": "approved_for_scheduler"}, story)
        return {"action": action, "target": target, "status": "approved", "note": "approved by a person; the scheduler carries it out, this tool does not"}
    pending_file.parent.mkdir(parents=True, exist_ok=True)
    pending_file.write_text(json.dumps(card, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    ledger_entry(root, {"action": action, "target": target, "result": "needs_decision"}, story)
    return dict(card, status="needs_decision")
