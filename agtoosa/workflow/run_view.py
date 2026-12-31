"""What Studio shows about agent runs (DEV-297): a read-only model over the dispatcher's local files.

It never writes, approves or dispatches. Everything here that a run could have written (summaries, check output,
diffs, logs, notes, card text) is returned as plain strings; the page shows them as text only.
"""

import datetime
import json
import os
import re
import shlex
import socket
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core.security import redact_secrets
from agtoosa.core.story_ids import story_order
from agtoosa.security import approvals
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import dispatch as dp
from agtoosa.workflow import dispatch_recovery as dr
from agtoosa.workflow import project_manager as pm
from agtoosa.workflow import spec_model as sm

FILE_LIMIT = 200_000  # bytes of a diff, log or note sent to the page
WAITING_STATUSES = ("planned", "draft", "build-ready", "in progress", "approved")
_RUN_ID = re.compile(r"DEV-\d+[a-z]?-[A-Za-z0-9._-]+")
_STORY = re.compile(r"DEV-\d+[a-z]?")
_TARGET = re.compile(r"[A-Za-z0-9._/#-]+")


def _load_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _number(value: Any) -> float:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def _strings(value: Any) -> List[str]:
    return [v for v in value if isinstance(v, str)] if isinstance(value, list) else []


def _switch_list(value: Any) -> List[Dict[str, str]]:
    if not isinstance(value, list):
        return []
    return [{k: str(s.get(k, "")) for k in ("from", "to", "reason", "at")} for s in value if isinstance(s, dict)]


class RunView:
    """Runs, units, waiting decisions and approval state of one workspace."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()

    # -- sources ---------------------------------------------------------------------------------

    def _records(self) -> List[Dict[str, Any]]:
        """Finished runs from the journal, oldest first. Damaged or foreign lines are skipped."""
        try:
            lines = (self.root / dp.JOURNAL).read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            return []
        out = []
        for line in lines:
            try:
                record = json.loads(line)
                story = record["stories"][0]
                if not (_RUN_ID.fullmatch(record["id"]) and _STORY.fullmatch(story) and isinstance(record["unit"], str)):
                    continue
            except (ValueError, KeyError, TypeError, IndexError):
                continue
            out.append(dict(record, story=story))
        return out

    def _alive(self) -> bool:
        """Whether a dispatch holds the lock and its process has not certainly gone."""
        lock = self.root / dp.LOCK
        if not os.path.lexists(lock):
            return False
        owner = _load_json(lock / dr.OWNER)
        try:
            if str(owner["host"]) != socket.gethostname():
                return True
            return not dr.owner_gone(int(owner["pid"]), str(owner.get("start") or ""), str(owner.get("boot") or ""))
        except (KeyError, ValueError, TypeError):
            return True  # an unreadable lock is treated as held, as the dispatcher does

    def _unfinished(self, alive: bool) -> List[Dict[str, Any]]:
        """Units that started and have no final record: running, or left by a dispatch that died."""
        state = _load_json(self.root / dr.STATE)
        story, units = state.get("story"), state.get("units")
        if not (isinstance(story, str) and _STORY.fullmatch(story) and isinstance(units, dict)):
            return []
        phases = _load_json(self.root / dp.ACTIVE).get("runs")
        phases = phases if isinstance(phases, dict) else {}
        now = datetime.datetime.now(datetime.timezone.utc)
        out = []
        for unit_id, entry in units.items():
            if not isinstance(entry, dict) or not _RUN_ID.fullmatch(str(entry.get("run_id", ""))):
                continue
            phase = str(phases.get(unit_id, "running"))
            attempt = re.search(r"attempt (\d+)", phase)
            try:
                seconds = (now - datetime.datetime.fromisoformat(entry["started_at"])).total_seconds()
            except (KeyError, ValueError, TypeError):
                seconds = 0.0
            out.append({
                "id": entry["run_id"], "story": story, "unit": str(unit_id),
                "status": ("checking" if phase == "checking" else "running") if alive else "interrupted",
                "agent": str(entry.get("agent") or state.get("agent") or ""),
                "attempts": int(attempt.group(1) if attempt else _number(entry.get("attempts"))),
                "tokens": int(_number(entry.get("tokens"))), "seconds": round(max(seconds, 0.0), 1) if alive else 0.0,
                "switches": _switch_list(entry.get("switches")), "started_at": str(entry.get("started_at", "")),
                "summary": "" if alive else "The dispatch stopped before this run was recorded.",
                "unfinished": True,
            })
        return out

    def _runs(self, alive: bool) -> List[Dict[str, Any]]:
        records = self._records()
        recorded = {r["id"] for r in records}
        return records + [r for r in self._unfinished(alive) if r["id"] not in recorded]

    # -- overview --------------------------------------------------------------------------------

    @staticmethod
    def _row(run: Dict[str, Any]) -> Dict[str, Any]:
        return {"run_id": run["id"], "state": str(run.get("status", "")), "agent": str(run.get("agent", "")),
                "attempts": int(_number(run.get("attempts"))), "seconds": _number(run.get("seconds")),
                "tokens": int(_number(run.get("tokens"))), "switches": _switch_list(run.get("switches")),
                "summary": redact_secrets(str(run.get("summary", "")))}

    def _spec(self, story: str) -> Optional[Dict[str, Any]]:
        try:
            return sm.read(self.root, story)
        except (OSError, ValueError):
            return None

    def _units(self, spec: Optional[Dict[str, Any]], runs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """One row per unit: its latest run, earlier run ids, or "not started"."""
        by_unit: Dict[str, List[Dict[str, Any]]] = {}
        for run in runs:
            by_unit.setdefault(run["unit"], []).append(run)
        titles: Dict[str, str] = {}
        if spec:
            try:
                titles = {u["id"]: u["title"] for u in dp.units_of(spec)}
            except ValueError:
                pass
        rows = []
        for unit_id in list(titles) + [u for u in by_unit if u not in titles]:
            history = by_unit.get(unit_id, [])
            row = self._row(history[-1]) if history else {
                "run_id": "", "state": "not started", "agent": "", "attempts": 0, "seconds": 0, "tokens": 0,
                "switches": [], "summary": ""}
            row.update({"unit": unit_id, "title": titles.get(unit_id, ""),
                        "earlier": [{"run_id": r["id"], "state": str(r.get("status", ""))} for r in history[:-1]]})
            rows.append(row)
        return rows

    def _approval(self, spec: Dict[str, Any], alive_story: str) -> Dict[str, Any]:
        """Spec approval state and, while work is left, the command a person runs next."""
        story = spec["story"]
        signature = approvals.spec_signature(self.root, story, self.root / spec["path"])
        out = {"approved": signature.check.valid, "required": signature.required,
               "reason": signature.check.reason, "command": ""}
        if any(not t["done"] for t in spec["tasks"]):
            if signature.problem or not bl.is_ready(spec["status"]):
                out["command"] = f"agtoosa spec approve {story}"
            elif story != alive_story:
                out["command"] = f"agtoosa build {story} --dispatch"
        return out

    def _cards(self) -> List[Dict[str, str]]:
        out = []
        for card in pm.pending_cards(self.root):
            if not isinstance(card, dict):
                continue
            action, target = str(card.get("action", "")), str(card.get("target", ""))
            command = ""
            if action == "dispatch" and _STORY.fullmatch(target):
                command = f"agtoosa build {target} --dispatch"
            elif action in pm.GATED_ACTIONS and _TARGET.fullmatch(target) and not target.startswith("-"):
                command = f"agtoosa plan act {action} {shlex.quote(target)} --approve"
            out.append({"action": action, "target": target, "question": redact_secrets(str(card.get("question", ""))),
                        "command": command})
        return out

    def _waiting_stories(self) -> List[str]:
        specs = self.root / "docs" / "specs"
        out = []
        for path in sorted(specs.glob("spec-DEV-*.md")) if specs.is_dir() else []:
            found = re.match(r"spec-(DEV-\d+[a-z]?)\b", path.name)
            try:
                status = bl.status_of(path.read_text(encoding="utf-8", errors="replace")).lower()
            except OSError:
                continue
            if found and status.startswith(WAITING_STATUSES):
                out.append(found.group(1))
        return out

    def run_overview(self) -> Dict[str, Any]:
        alive = self._alive()
        runs = self._runs(alive)
        cards = self._cards()
        running = next((r["story"] for r in runs if alive and r.get("unfinished")), "")
        names = {r["story"] for r in runs} | {c["target"] for c in cards if _STORY.fullmatch(c["target"])}
        names |= set(self._waiting_stories())
        stories = []
        for story in sorted(names, key=lambda s: story_order(s), reverse=True):
            spec = self._spec(story)
            mine = [r for r in runs if r["story"] == story]
            entry = {"story": story, "title": spec["title"] if spec else "",
                     "status": spec["status"] if spec else "no spec found", "units": self._units(spec, mine),
                     "approval": self._approval(spec, running) if spec else None, "recover_command": ""}
            if not alive and any(r.get("unfinished") for r in mine):
                entry["recover_command"] = f"agtoosa build {story} --dispatch --recover"
            stories.append(entry)
        return {"running": alive, "stories": stories, "decisions": cards}

    # -- one run ---------------------------------------------------------------------------------

    def _run_file(self, run_id: str, suffix: str, tail: bool = False) -> Dict[str, Any]:
        """A file under ``.agtoosa/runs/``. The path comes from the run id alone, and links are not followed."""
        folder = self.root / dp.RUNS
        path = folder / f"{run_id}{suffix}"
        empty = {"text": "", "truncated": False}
        try:
            if folder.resolve() != folder or path.is_symlink() or not path.is_file():
                return empty
            size = path.stat().st_size
            with path.open("rb") as handle:
                if tail and size > FILE_LIMIT:
                    handle.seek(size - FILE_LIMIT)
                data = handle.read(FILE_LIMIT)
        except OSError:
            return empty
        return {"text": redact_secrets(data.decode("utf-8", "replace")), "truncated": size > FILE_LIMIT}

    def run_detail(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Everything about one known run; None for an id that no run has."""
        if not _RUN_ID.fullmatch(run_id or ""):
            return None
        run = next((r for r in reversed(self._runs(self._alive())) if r["id"] == run_id), None)
        if run is None:
            return None
        checks = run.get("checks") if isinstance(run.get("checks"), list) else []
        out = self._row(run)
        out.update({
            "story": run["story"], "unit": run["unit"], "branch": str(run.get("branch", "")),
            "started_at": str(run.get("started_at", "")), "unfinished": bool(run.get("unfinished")),
            "files": _strings(run.get("files")),
            "checks": [{"name": str(c.get("name", "")), "ok": c.get("ok") is True, "stage": str(c.get("stage", "")),
                        "attempt": int(_number(c.get("attempt")))} for c in checks if isinstance(c, dict)],
            "diff": self._run_file(run_id, ".diff"), "log": self._run_file(run_id, ".log", tail=True),
            "handoff": self._run_file(run_id, ".handoff.md"),
        })
        return out
