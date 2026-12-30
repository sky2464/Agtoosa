"""Usage-limit-aware run queue for unattended agent work (DEV-249).

A file-backed queue (``.agtoosa/queue/queue.json``). Items wait, run (up to a concurrency cap) and finish. When a run ends with
a usage-limit error the item goes back to *waiting* without spending an attempt and the whole queue pauses until the reset
time (parsed from the message, else a default). Nothing is dropped, and the queue survives a restart: items left running by a
dead process are reclaimed. The executor is injected, so the queue logic is testable without a model.
"""

import datetime
import json
import os
import re
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

from agtoosa.core.local_process import pid_running, replace_when_free

QUEUE = Path(".agtoosa") / "queue" / "queue.json"
LIMIT = re.compile(r"(?i)(usage limit|rate limit|limit reached|too many requests|\b429\b|quota exceeded|resets? (at|in))")
RESET_AT = re.compile(r"(?i)resets? at\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?")
RESET_IN = re.compile(r"(?i)(?:resets?|try again) in\s+(\d+)\s*(second|minute|hour)s?")
DEFAULT_PAUSE_MINUTES = 30
MAX_ATTEMPTS = 3
STALE_RUNNING_SECONDS = 6 * 3600


class QueueError(ValueError):
    pass


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def _iso(d: datetime.datetime) -> str:
    return d.isoformat()


@contextmanager
def _locked(root: Path) -> Iterator[None]:
    lock = root / QUEUE.parent / "lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    for _ in range(200):
        try:
            os.mkdir(lock)
            break
        except (FileExistsError, PermissionError) as exc:
            if isinstance(exc, PermissionError) and os.name != "nt":
                raise  # on Windows it means the last holder's lock is still being removed
            try:
                if time.time() - lock.stat().st_mtime > 30:
                    os.rmdir(lock)  # a crashed holder; locks are held for milliseconds
            except OSError:
                pass
            time.sleep(0.02)
    else:
        raise QueueError("queue is locked by another process")
    try:
        yield
    finally:
        try:
            os.rmdir(lock)
        except OSError:
            pass


def _load(root: Path) -> Dict[str, Any]:
    path = root / QUEUE
    if not path.is_file():
        return {"version": 1, "concurrency": 1, "paused_until": None, "pause_reason": "", "next_id": 1, "items": []}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise QueueError(f"queue file is damaged ({exc}); fix or remove {QUEUE}") from exc


def _save(root: Path, data: Dict[str, Any]) -> None:
    path = root / QUEUE
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    replace_when_free(tmp, path)


def enqueue(root: Path, argv: List[str], max_seconds: int = 1800, name: str = "") -> Dict[str, Any]:
    if not argv:
        raise QueueError("a command is required")
    with _locked(root):
        q = _load(root)
        item = {"id": q["next_id"], "name": name or " ".join(argv)[:60], "argv": argv, "max_seconds": max_seconds, "state": "waiting",
                "attempts": 0, "limit_hits": 0, "added": _iso(_now()), "exit_code": None}
        q["next_id"] += 1
        q["items"].append(item)
        _save(root, q)
    return item


def set_concurrency(root: Path, n: int) -> None:
    if n < 1:
        raise QueueError("concurrency must be at least 1")
    with _locked(root):
        q = _load(root)
        q["concurrency"] = n
        _save(root, q)


def recover(root: Path, now: Optional[datetime.datetime] = None) -> int:
    """Items left 'running' by a process that died go back to waiting. Returns how many."""
    now = now or _now()
    n = 0
    with _locked(root):
        q = _load(root)
        for it in q["items"]:
            if it["state"] == "running":
                started = datetime.datetime.fromisoformat(it["started"]) if it.get("started") else None
                pid_alive = bool(it.get("pid")) and _alive(it["pid"])
                if not pid_alive or (started and (now - started).total_seconds() > STALE_RUNNING_SECONDS):
                    it["state"], n = "waiting", n + 1
        _save(root, q)
    return n


def _alive(pid: int) -> bool:
    return pid_running(pid)


def parse_reset(text: str, now: Optional[datetime.datetime] = None) -> Optional[datetime.datetime]:
    now = now or _now()
    m = RESET_IN.search(text)
    if m:
        unit = {"second": 1, "minute": 60, "hour": 3600}[m.group(2).lower()]
        return now + datetime.timedelta(seconds=int(m.group(1)) * unit)
    m = RESET_AT.search(text)
    if m:
        hour, minute, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
        if ap == "pm" and hour < 12:
            hour += 12
        if ap == "am" and hour == 12:
            hour = 0
        if hour > 23 or minute > 59:
            return None
        t = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
        return t if t > now else t + datetime.timedelta(days=1)
    return None


def is_limit_error(text: str) -> bool:
    return bool(LIMIT.search(text or ""))


def claim(root: Path, now: Optional[datetime.datetime] = None) -> List[Dict[str, Any]]:
    """Move up to (concurrency - running) waiting items to running. Nothing is claimed while paused."""
    now = now or _now()
    with _locked(root):
        q = _load(root)
        if q["paused_until"] and now < datetime.datetime.fromisoformat(q["paused_until"]):
            return []
        q["paused_until"], q["pause_reason"] = None, ""
        room = q["concurrency"] - sum(1 for i in q["items"] if i["state"] == "running")
        claimed = []
        for it in q["items"]:
            if room <= 0:
                break
            if it["state"] == "waiting":
                it.update(state="running", started=_iso(now), pid=os.getpid())
                claimed.append(dict(it))
                room -= 1
        _save(root, q)
    return claimed


def finish(root: Path, item_id: int, exit_code: int, output: str = "", now: Optional[datetime.datetime] = None,
           pause_minutes: int = DEFAULT_PAUSE_MINUTES) -> Dict[str, Any]:
    now = now or _now()
    with _locked(root):
        q = _load(root)
        it = next((i for i in q["items"] if i["id"] == item_id), None)
        if it is None:
            raise QueueError(f"no queue item {item_id}")
        if exit_code != 0 and is_limit_error(output):
            until = parse_reset(output, now) or now + datetime.timedelta(minutes=pause_minutes)
            it.update(state="waiting", limit_hits=it["limit_hits"] + 1, last_error="usage limit")
            q["paused_until"] = _iso(until)
            q["pause_reason"] = "usage limit reached"
        else:
            it["attempts"] += 1
            it["exit_code"] = exit_code
            it["state"] = "done" if exit_code == 0 else ("failed" if it["attempts"] >= MAX_ATTEMPTS else "waiting")
            if exit_code != 0:
                it["last_error"] = " ".join(output.split())[-200:]
        it.pop("pid", None)
        _save(root, q)
        return dict(it)


def status(root: Path, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    now = now or _now()
    q = _load(root)
    counts = {s: sum(1 for i in q["items"] if i["state"] == s) for s in ("waiting", "running", "done", "failed")}
    paused = bool(q["paused_until"] and now < datetime.datetime.fromisoformat(q["paused_until"]))
    return {"counts": counts, "concurrency": q["concurrency"], "paused": paused, "paused_until": q["paused_until"] if paused else None,
            "pause_reason": q["pause_reason"] if paused else "", "items": q["items"]}


def run_pending(root: Path, executor: Callable[[Dict[str, Any]], Dict[str, Any]], now: Optional[Callable[[], datetime.datetime]] = None) -> int:
    """Drain what can run now, one claim round at a time (the CLI uses threads; tests call this sequentially)."""
    done = 0
    while True:
        batch = claim(root, now() if now else None)
        if not batch:
            return done
        for it in batch:
            res = executor(it)
            finish(root, it["id"], res.get("exit_code", 1), res.get("output", ""), now() if now else None)
            done += 1
