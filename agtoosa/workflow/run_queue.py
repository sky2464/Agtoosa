"""Usage-limit-aware run queue for unattended agent work (DEV-249).

A file-backed queue (``.agtoosa/queue/queue.json``). Items wait, run (up to a concurrency cap) and finish. When a run ends with
a usage-limit error the item goes back to *waiting* without spending an attempt and the whole queue pauses until the reset
time (parsed from the message, else a default). Repeated limits eventually fail the item independently of ordinary attempts.
Nothing is dropped, and the queue survives a restart: items left running by a
dead process are reclaimed. The executor is injected, so the queue logic is testable without a model.
"""

import datetime
import json
import os
import re
import time
import uuid
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional

from agtoosa.core.local_process import pid_running, replace_when_free
from agtoosa.workflow.auto_refresh import _process_start_time

QUEUE = Path(".agtoosa") / "queue" / "queue.json"
LIMIT = re.compile(r"(?i)(usage limit|rate limit|limit reached|too many requests|\b429\b|quota exceeded|resets? (at|in))")
RESET_AT = re.compile(r"(?i)resets? at\s+(\d{1,2})(?::(\d{2}))?(?:\s*(am|pm))?\b(?!:)")
RESET_IN = re.compile(r"(?i)(?:resets?|try again) in\s+(\d+)\s*(second|minute|hour)s?\b")
DEFAULT_PAUSE_MINUTES = 30
MAX_ATTEMPTS = 3
MAX_LIMIT_HITS = 3

__benchmark_args__ = {"parse_reset": ("Usage limit reached. Your limit resets in 10 minutes",)}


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


def _next_position(q: Dict[str, Any]) -> int:
    """Allocate FIFO positions under the queue lock. Legacy items use their IDs."""
    position = q.get("next_position", q["next_id"])
    q["next_position"] = position + 1
    return position


def enqueue(root: Path, argv: List[str], max_seconds: int = 1800, name: str = "") -> Dict[str, Any]:
    if not argv:
        raise QueueError("a command is required")
    with _locked(root):
        q = _load(root)
        item = {"id": q["next_id"], "name": name or " ".join(argv)[:60], "argv": argv, "max_seconds": max_seconds, "state": "waiting",
                "attempts": 0, "limit_hits": 0, "added": _iso(_now()), "exit_code": None}
        item["position"] = _next_position(q)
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


def _owner_alive(item: Dict[str, Any]) -> bool:
    pid = item.get("pid")
    if not pid or not _alive(pid):
        return False
    # Legacy claims and restricted process tables may only give us a PID.
    started = item.get("owner_started")
    current = _process_start_time(pid) if started else None
    return not current or current == started


def recover(root: Path, now: Optional[datetime.datetime] = None) -> int:
    """Reclaim dead owners only. The executor enforces max_seconds, not the wall clock."""
    n = 0
    with _locked(root):
        q = _load(root)
        for it in q["items"]:
            if it["state"] == "running" and not _owner_alive(it):
                it.update(state="waiting", claim_id=None)
                it.pop("pid", None)
                it.pop("owner_started", None)
                n += 1
        if n:
            _save(root, q)
    return n


def _alive(pid: int) -> bool:
    return pid_running(pid)


def parse_reset(text: str, now: Optional[datetime.datetime] = None) -> Optional[datetime.datetime]:
    now = now or _now()
    m = RESET_IN.search(text)
    if m:
        unit = {"second": 1, "minute": 60, "hour": 3600}[m.group(2).lower()]
        try:
            seconds = int(m.group(1)) * unit
            return now + datetime.timedelta(seconds=seconds) if seconds else None
        except (ValueError, OverflowError):
            return None
    m = RESET_AT.search(text)
    if m:
        hour, minute, ap = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").lower()
        if ap and not 1 <= hour <= 12:
            return None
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


def claim(root: Path, now: Optional[datetime.datetime] = None, *, limit: Optional[int] = None) -> List[Dict[str, Any]]:
    """Move up to (concurrency - running) waiting items to running. Nothing is claimed while paused."""
    now = now or _now()
    with _locked(root):
        q = _load(root)
        if q["paused_until"] and now < datetime.datetime.fromisoformat(q["paused_until"]):
            return []
        q["paused_until"], q["pause_reason"] = None, ""
        room = q["concurrency"] - sum(1 for i in q["items"] if i["state"] == "running")
        if limit is not None:
            room = min(room, limit)
        claimed = []
        # Keep status in insertion order, but schedule retries behind waiting peers.
        for it in sorted(q["items"], key=lambda i: i.get("position", i["id"])):
            if room <= 0:
                break
            if it["state"] == "waiting":
                if not claimed:
                    owner_started = _process_start_time(os.getpid())
                it.update(state="running", started=_iso(now), pid=os.getpid(),
                          owner_started=owner_started, claim_id=uuid.uuid4().hex)
                claimed.append(dict(it))
                room -= 1
        _save(root, q)
    return claimed


def finish(root: Path, item_id: int, exit_code: int, output: str = "", now: Optional[datetime.datetime] = None,
           pause_minutes: int = DEFAULT_PAUSE_MINUTES, *, claim_id: Optional[str] = None) -> Dict[str, Any]:
    now = now or _now()
    with _locked(root):
        q = _load(root)
        it = next((i for i in q["items"] if i["id"] == item_id), None)
        if it is None:
            raise QueueError(f"no queue item {item_id}")
        # A stale result must not even pause the queue. Only pre-generation
        # records can still be completed via the legacy ID-only API.
        if "claim_id" in it or claim_id is not None:
            if (not claim_id or it.get("claim_id") != claim_id or it["state"] != "running"
                    or it.get("pid") != os.getpid() or not _owner_alive(it)):
                raise QueueError(f"stale claim for queue item {item_id}")
            it["claim_id"] = None
        if exit_code != 0 and is_limit_error(output):
            until = parse_reset(output, now)
            if until is None:
                try:
                    until = now + datetime.timedelta(minutes=pause_minutes)
                except (TypeError, ValueError, OverflowError):
                    until = now
                if until <= now:
                    until = now + datetime.timedelta(minutes=DEFAULT_PAUSE_MINUTES)
            it.update(state="waiting", limit_hits=it["limit_hits"] + 1, last_error="usage limit")
            if it["limit_hits"] >= MAX_LIMIT_HITS:
                it.update(state="failed", exit_code=exit_code, last_error="usage limit retry budget exhausted")
            else:
                it["position"] = _next_position(q)
            # Even the last hit signals a provider-wide pause for other jobs.
            if q["paused_until"]:
                until = max(until, datetime.datetime.fromisoformat(q["paused_until"]))
            q["paused_until"] = _iso(until)
            q["pause_reason"] = "usage limit reached"
        else:
            it["attempts"] += 1
            it["exit_code"] = exit_code
            it["state"] = "done" if exit_code == 0 else ("failed" if it["attempts"] >= MAX_ATTEMPTS else "waiting")
            if exit_code != 0:
                it["last_error"] = " ".join(output.split())[-200:]
        it.pop("pid", None)
        it.pop("owner_started", None)
        _save(root, q)
        return dict(it)


def status(root: Path, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    now = now or _now()
    q = _load(root)
    counts = {s: sum(1 for i in q["items"] if i["state"] == s) for s in ("waiting", "running", "done", "failed")}
    paused = bool(q["paused_until"] and now < datetime.datetime.fromisoformat(q["paused_until"]))
    return {"counts": counts, "concurrency": q["concurrency"], "paused": paused, "paused_until": q["paused_until"] if paused else None,
            "pause_reason": q["pause_reason"] if paused else "", "items": q["items"]}


def drain(root: Path, executor: Callable[[Dict[str, Any]], Dict[str, Any]],
          now: Optional[Callable[[], datetime.datetime]] = None) -> Dict[str, Any]:
    """Run available work, counting only outcomes recorded by this drain."""
    clock = now or _now
    cap = status(root, clock())["concurrency"]
    outcomes: Dict[int, str] = {}
    attempts = 0
    pending = {}
    with ThreadPoolExecutor(max_workers=cap) as pool:
        while True:
            # The lock in claim also accounts for other drains and cap changes.
            for item in claim(root, clock(), limit=cap - len(pending)):
                pending[pool.submit(executor, item)] = item
            if not pending:
                break
            completed, _ = wait(pending, return_when=FIRST_COMPLETED)
            for future in completed:
                item = pending.pop(future)
                try:
                    result = future.result()
                    code, output = result.get("exit_code", 1), result.get("output", "")
                except Exception:
                    # Never persist arbitrary exception details from the executor.
                    code, output = 1, "executor failed"
                saved = finish(root, item["id"], code, output, clock(), claim_id=item["claim_id"])
                outcomes[item["id"]] = saved["state"]
                attempts += 1
    current = status(root, clock())
    return {
        "ran": len(outcomes), "attempts": attempts,
        "done": sum(state == "done" for state in outcomes.values()),
        "failed": sum(state == "failed" for state in outcomes.values()),
        "waiting": sum(state == "waiting" for state in outcomes.values()),
        "paused": current["paused"], "paused_until": current["paused_until"],
    }


def run_pending(root: Path, executor: Callable[[Dict[str, Any]], Dict[str, Any]], now: Optional[Callable[[], datetime.datetime]] = None) -> int:
    """Preserve the original attempt count, including retries and limit hits."""
    return drain(root, executor, now)["attempts"]
