"""Read models and the two actions behind Studio's Home, Specs, Plan and Agents screens (DEV-291).

The graph server receives one of these at launch. Every view renders the shared project snapshot,
so Studio, ``agtoosa next`` and the MCP work-order tool agree on the next step.
"""

import datetime
import json
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core.story_ids import story_order
from agtoosa.security import approvals
from agtoosa.workflow import next_router, plan_forecast, planning, project_state, spec_authoring, spec_drift, spec_model
from agtoosa.workflow import plan_sync
from agtoosa.workflow.build_loop import is_ready
from agtoosa.workflow.old_plan import has_old_layout
from agtoosa.workflow.run_view import RunView

CACHE_SECONDS = 2.0
ACTION_LOG = Path(".agtoosa") / "studio-actions.jsonl"
RUN_LOG = Path(".agtoosa") / "studio-run.log"
SHOWN_DONE = 5


class StudioActionError(ValueError):
    """An approve or run request that cannot be carried out; the message is shown in the page."""


def _day_text(value: Any) -> Optional[str]:
    return value.isoformat() if isinstance(value, datetime.date) else (str(value) if value else None)


class StudioData:
    def __init__(self, root: Path, store: Any = None, spawn: Callable[..., Any] = subprocess.Popen,
                 clock: Callable[[], float] = time.monotonic):
        self.root = Path(root).resolve()
        self.store = store
        self.runs = RunView(self.root)
        self._spawn = spawn
        self._clock = clock
        self._lock = threading.Lock()  # one snapshot refresh at a time
        self._cache: Dict[str, Any] = {}
        self._process: Any = None

    def _cached(self, key: str, build: Callable[[], Any]) -> Any:
        with self._lock:
            hit = self._cache.get(key)
            if hit and self._clock() - hit[0] < CACHE_SECONDS:
                return hit[1]
            value = build()
            self._cache[key] = (self._clock(), value)
            return value

    def forget(self) -> None:
        with self._lock:
            self._cache.clear()

    # -- views -----------------------------------------------------------------------------------

    def _forecast(self) -> Dict[str, Any]:
        try:
            result = plan_forecast.forecast(planning.load(self.root))
        except (planning.PlanError, OSError, ValueError, KeyError):
            return {"status": "no_plan", "message": "No plan yet. It appears once specs exist."}
        return {"status": "insufficient_history" if result.get("insufficient_history") else "ready",
                "message": str(result.get("message") or ""), "samples": result.get("sample_size"),
                "finish_50": _day_text(result.get("finish_50")), "finish_80": _day_text(result.get("finish_80"))}

    def review(self) -> Dict[str, Any]:
        """The last review, its reasons and whether it still describes the current code (DEV-426)."""
        return self._cached("review", lambda: project_state.review_state(
            self.store or project_state.open_store(self.root), self.root))

    def home(self, private: bool = False) -> Dict[str, Any]:
        """The next step, forecast, graph health, running agents and waiting decisions."""
        snap = self._cached("snapshot", lambda: project_state.snapshot(self.root, self.store))
        data = {"next": snap["next"], "forecast": self._cached("forecast", self._forecast), "graph": dict(snap["graph"], review=self.review()),
                "running": len(snap["runs"]["active"]), "waiting": len(snap["waiting"]), "decisions": []}
        if private:
            data["decisions"] = [str(card.get("question", "")) for card in snap["waiting"]]
        return data

    def _spec_entry(self, story: Any, inputs: Dict[str, Any], findings: List[Any], private: bool) -> Optional[Dict[str, Any]]:
        try:
            spec = spec_model.read(self.root, story.id)
        except (OSError, ValueError):
            return None
        proofs = inputs["proofs"]
        entry = {"story": story.id, "title": spec["title"] or story.title, "status": spec["status"],
                 "done": sum(1 for t in spec["tasks"] if t["done"]), "total": len(spec["tasks"]),
                 "criteria": [{"id": ac["id"], "text": ac["text"],
                               "proof": sorted(proofs.get((story.id, ac["id"]), set()))} for ac in spec["acs"]],
                 "drift": [f.message for f in findings if f.path == spec["path"]], "approval": None}
        if private:
            signature = approvals.spec_signature(self.root, story.id, self.root / spec["path"])
            details = signature.check.to_dict()
            entry["approval"] = {"approved": signature.check.valid, "reason": signature.check.reason,
                                 "approver": details["approver"], "made_by": details["made_by"],
                                 "required": signature.required, "problem": signature.problem,
                                 "ready": is_ready(spec["status"]) and not signature.problem}
        return entry

    def _specs(self, private: bool) -> Dict[str, Any]:
        stories = next_router.load_stories(self.root)
        open_ones = next_router.backlog(stories)
        done = [s for s in stories.values() if s.has_spec and s not in open_ones]
        done.sort(key=lambda s: story_order(s.id), reverse=True)
        collected = spec_drift.collect_inputs(self.root, None)
        inputs = {"proofs": spec_drift.proof_pairs(collected["tests_now"])}
        try:
            findings = spec_drift.run(self.root)["findings"]
        except (OSError, ValueError):
            findings = []
        entries = [self._spec_entry(s, inputs, findings, private) for s in
                   [s for s in open_ones if s.has_spec] + done[:SHOWN_DONE]]
        return {"stories": [e for e in entries if e],
                "empty": self._old_plan_note() or "No specs yet. Start with: agtoosa spec new \"...\""}

    def _old_plan_note(self) -> str:
        """Open stories that only an older Master-Plan lists, or an empty string."""
        rows = [s for s in next_router.backlog(next_router.load_stories(self.root)) if s.old_plan]
        if not rows:
            return ""
        shown = "; ".join(f"{s.id} {s.title} ({s.status})" for s in rows[:SHOWN_DONE])
        move = " Preview the move with: agtoosa migrate legacy" if has_old_layout(self.root) else ""
        return f"Open in the older Master-Plan layout: {shown}.{move}"

    def specs(self, private: bool = False) -> Dict[str, Any]:
        return self._cached(f"specs:{private}", lambda: self._specs(private))

    def plan(self) -> Dict[str, Any]:
        def build() -> Dict[str, Any]:
            empty = {"rows": [], "critical_path": [], "finish": None, "forecast": self._forecast(),
                     "empty": self._old_plan_note() or "No plan yet. It appears once specs exist."}
            try:
                plan = planning.load(self.root)
                schedule = planning.schedule(plan, datetime.date.today())
            except (planning.PlanError, OSError, ValueError, KeyError):
                return empty
            rows = [{"story": sid, "title": str(plan["stories"][sid].get("title", "")),
                     "status": str(plan["stories"][sid].get("status", "")), "start": _day_text(r["start"]),
                     "finish": _day_text(r["finish"]), "critical": r["critical"], "unestimated": r["unestimated"]}
                    for sid, r in schedule["rows"].items() if not r["done"]]
            return dict(empty, rows=rows, critical_path=schedule["critical_path"], finish=_day_text(schedule["finish"]),
                        empty=self._old_plan_note() or "Nothing open in the plan.")
        return self._cached("plan", build)

    def running(self) -> bool:
        ours = self._process is not None and self._process.poll() is None
        return ours or self.runs.run_overview()["running"]

    def agents(self) -> Dict[str, Any]:
        """Live runs, budget used and stop reasons, plus the stories that can be started."""
        overview = self.runs.run_overview()
        used = {"tokens": 0, "seconds": 0}
        stopped = []
        for story in overview["stories"]:
            for unit in story["units"]:
                used["tokens"] += int(unit.get("tokens") or 0)
                used["seconds"] += int(unit.get("seconds") or 0)
                if unit.get("state") not in ("passed", "running", "pending", ""):
                    if unit.get("run_id"):
                        stopped.append({"story": story["story"], "unit": unit.get("unit"), "state": unit.get("state"),
                                        "reason": unit.get("summary", "")})
        runnable = []
        for entry in self.specs(private=True)["stories"]:
            if entry["approval"]["ready"] and entry["done"] < entry["total"]:
                runnable.append({"story": entry["story"], "title": entry["title"]})
        return {"running": self.running(), "used": used, "stopped": stopped, "runnable": runnable}

    # -- actions: only ever called for a request that carries a person's session -------------------

    def _record(self, action: str, story: str, outcome: str) -> None:
        path = self.root / ACTION_LOG
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"at": datetime.datetime.now(datetime.timezone.utc).isoformat(), "action": action,
                                     "story": story, "outcome": outcome}) + "\n")

    def _story_id(self, value: Any) -> str:
        story = str(value or "")
        if story not in next_router.load_stories(self.root):
            raise StudioActionError("unknown story")
        return story

    def approve(self, value: Any) -> Dict[str, Any]:
        story = self._story_id(value)
        try:
            result = spec_authoring.approve(self.root, story, made_by="studio")
        except (ValueError, OSError) as exc:
            self._record("approve", story, f"refused: {exc}")
            raise StudioActionError(str(exc)) from exc
        plan_sync.sync_safely(self.root, "approve")
        self._record("approve", story, "approved")
        self.forget()
        return {"story": story, "approved_by": result["approved_by"]}

    def start_run(self, value: Any) -> Dict[str, Any]:
        """Start ``agtoosa next auto`` for one approved story. It stops at a branch ready for review."""
        story = self._story_id(value)
        try:
            path = spec_authoring.find_spec(self.root, story)
            problem = approvals.spec_signature(self.root, story, path).problem
            if problem:
                raise StudioActionError(problem)
            if not is_ready(spec_model.read(self.root, story)["status"]):
                raise StudioActionError(f"{story} is not build-ready; approve it first")
            if self.running():
                raise StudioActionError("A dispatch is already running.")
            log = self.root / RUN_LOG
            log.parent.mkdir(parents=True, exist_ok=True)
            with log.open("ab") as handle:
                self._process = self._spawn(
                    [sys.executable, "-m", "agtoosa", "-C", str(self.root), "next", "auto", "--story", story],
                    cwd=str(self.root), stdin=subprocess.DEVNULL, stdout=handle, stderr=subprocess.STDOUT,
                    start_new_session=True)
        except (ValueError, OSError) as exc:
            self._record("run", story, f"refused: {exc}")
            raise StudioActionError(str(exc)) from exc
        self._record("run", story, "started")
        self.forget()
        return {"story": story, "started": True}
