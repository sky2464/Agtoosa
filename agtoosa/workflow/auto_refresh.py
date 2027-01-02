"""Bring the knowledge graph up to date before a read command answers (DEV-287).

The check is cheap when nothing changed: stored size and modified time settle most files
without reading them. When changes exist, one writer refreshes under a lock with a time limit
and a changed-file cap; if either is reached the caller keeps answering from the last complete
snapshot and reports how many files are stale.
"""

from __future__ import annotations

import errno
import json
import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from agtoosa.core.local_process import pid_running, windows_start_time
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.review.freshness import workspace_changes

MAX_CHANGED_FILES = 200
TIME_LIMIT_SECONDS = 2.0
POLL_INTERVAL_SECONDS = 0.02
LOCK_FILENAME = "refresh.lock"
LOG_FILENAME = "refresh.log"


@dataclass
class RefreshResult:
    """What a changed-file check and the refresh it triggered did."""

    changed: List[str] = field(default_factory=list)
    refreshed: bool = False
    failed: List[str] = field(default_factory=list)
    duration_ms: float = 0.0
    stale: bool = False
    stale_count: int = 0
    reason: str = ""
    lock_reclaimed: bool = False

    @property
    def fresh(self) -> bool:
        """True only when the graph may be quoted as current: nothing stale and nothing that failed to parse."""
        return not self.stale and not self.failed

    @property
    def stale_label(self) -> Optional[str]:
        if not self.stale:
            return None
        return f"⚠️  Graph is stale: {self.stale_count} stale file(s); answers come from the last complete snapshot. Run `agtoosa graph build` to refresh."

    @property
    def failure_label(self) -> Optional[str]:
        if not self.failed:
            return None
        shown = ", ".join(self.failed[:5]) + (f" and {len(self.failed) - 5} more" if len(self.failed) > 5 else "")
        return f"⚠️  Kept previous graph data for {len(self.failed)} file(s) that failed to parse: {shown}"


def changed_files(workspace_root: Path, store: GraphStore, *, use_stat: bool = True) -> List[str]:
    """Paths added, modified or deleted since the stored fingerprints."""
    return workspace_changes(store, workspace_root, use_stat=use_stat).changed


def _process_start_time(pid: int) -> Optional[str]:
    """A value that changes when a pid is reused, or None when it cannot be read."""
    if os.name == "nt":
        started = windows_start_time(pid)
        return f"windows:{started}" if started else None
    try:
        stat_text = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8", errors="replace")
        rest = stat_text[stat_text.rfind(")") + 2:].split()
        return f"linux:{rest[19]}"
    except (OSError, IndexError):
        pass
    if not sys.platform.startswith(("darwin", "freebsd", "openbsd", "netbsd")):
        return None
    try:
        proc = subprocess.run(
            ["ps", "-o", "lstart=", "-p", str(pid)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=1,
            env={**os.environ, "LC_ALL": "C"},
        )
    except (OSError, subprocess.SubprocessError):
        return None
    value = " ".join(proc.stdout.split())
    return f"ps:{value}" if proc.returncode == 0 and value else None


def _read_lock(path: Path) -> Optional[Dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _lock_is_stale(info: Optional[Dict]) -> bool:
    if not info:
        return True
    pid = info.get("pid")
    if not isinstance(pid, int) or pid <= 0:
        return True
    if not pid_running(pid):
        return True
    recorded = info.get("start_time")
    if recorded:
        current = _process_start_time(pid)
        if current is not None and current != recorded:
            return True  # the pid is alive, but it belongs to another process now
    return False


def _try_create_lock(path: Path) -> Optional[str]:
    token = os.urandom(8).hex()
    info = {
        "pid": os.getpid(),
        "start_time": _process_start_time(os.getpid()),
        "token": token,
        "created_at": time.time(),
    }
    payload = json.dumps(info)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{token}.tmp")
    try:
        with open(tmp, "w", encoding="utf-8") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp, path)
            return token
        except FileExistsError:
            return None
        except OSError as exc:
            if os.name == "nt" and exc.errno == errno.EACCES:
                return None  # the last holder's lock is still being removed; the caller tries again
            if exc.errno not in (errno.EPERM, errno.EXDEV, errno.ENOTSUP, getattr(errno, "EOPNOTSUPP", errno.ENOTSUP)):
                raise
            fd = None
            try:
                fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                os.write(fd, payload.encode("utf-8"))
                os.fsync(fd)
                return token
            except FileExistsError:
                return None
            finally:
                if fd is not None:
                    os.close(fd)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass


def _acquire_lock(path: Path, deadline: float) -> Tuple[Optional[str], bool]:
    """Wait for the single-writer lock; return (token, reclaimed_stale_lock)."""
    reclaimed = False
    while True:
        token = _try_create_lock(path)
        if token is not None:
            return token, reclaimed
        info = _read_lock(path)
        if _lock_is_stale(info):
            try:
                path.unlink()
                reclaimed = True
                continue
            except FileNotFoundError:
                continue
            except OSError:
                pass
        if time.monotonic() >= deadline:
            return None, reclaimed
        time.sleep(POLL_INTERVAL_SECONDS)


def _release_lock(path: Path, token: str) -> None:
    info = _read_lock(path)
    if info and info.get("token") == token:
        try:
            path.unlink()
        except OSError:
            pass


def _log_refresh(store: GraphStore, result: RefreshResult) -> None:
    """Record duration, counts and outcome locally, never source text."""
    outcome = "refreshed" if result.refreshed else ("stale" if result.stale else "fresh")
    entry = {
        "at": datetime.now(timezone.utc).isoformat(),
        "duration_ms": result.duration_ms,
        "changed_file_count": len(result.changed),
        "failed_file_count": len(result.failed),
        "stale_file_count": result.stale_count,
        "outcome": outcome,
        "reason": result.reason,
    }
    try:
        path = store.db_path.parent / LOG_FILENAME
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry) + "\n")
    except OSError:
        pass


def is_scan_graph(store: GraphStore) -> bool:
    """A scan graph lives in a scan directory beside its meta.json and is read-only."""
    try:
        return (store.db_path.parent / "meta.json").is_file()
    except OSError:
        return False


def refresh_for_read(workspace_root: Path, store: GraphStore, *, no_refresh: bool = False,
                     read_only: bool = False, json_output: bool = False,
                     announce: bool = True) -> RefreshResult:
    """Refresh before a CLI/MCP read answers; print stale and parse-failure labels when needed."""
    if no_refresh or read_only or is_scan_graph(store) or not store.get_fingerprints():
        return RefreshResult()
    result = refresh_graph(workspace_root, store)
    if announce:
        for label in (result.failure_label, result.stale_label):
            if label:
                print(label, file=sys.stderr if json_output else sys.stdout)
    return result


def _read_failures(store: GraphStore) -> List[str]:
    try:
        failures = json.loads(store.get_metadata("parse_failures") or "[]")
        return failures if isinstance(failures, list) else []
    except (TypeError, ValueError):
        return []


def refresh_graph(workspace_root: Path, store: GraphStore,
                  engine: Optional[ParserEngine] = None) -> RefreshResult:
    """Refresh the graph when files changed, within the file cap and time limit."""
    started = time.monotonic()
    deadline = started + TIME_LIMIT_SECONDS
    changes = workspace_changes(store, workspace_root, use_stat=True)
    result = RefreshResult(changed=changes.changed)
    if changes.is_empty:
        result.duration_ms = round((time.monotonic() - started) * 1000, 2)
        return result

    def stale(reason: str, files: List[str]) -> RefreshResult:
        result.stale = True
        result.stale_count = len(files)
        result.reason = reason
        result.duration_ms = round((time.monotonic() - started) * 1000, 2)
        _log_refresh(store, result)
        return result

    if len(changes.changed) > MAX_CHANGED_FILES:
        return stale("too_many_changes", changes.changed)
    if time.monotonic() > deadline:
        return stale("timeout", changes.changed)

    lock_path = store.db_path.parent / LOCK_FILENAME
    token, reclaimed = _acquire_lock(lock_path, deadline)
    result.lock_reclaimed = reclaimed
    if token is None:
        return stale("locked", changes.changed)

    try:
        # Another reader may have refreshed while we waited for the lock.
        changes = workspace_changes(store, workspace_root, use_stat=True)
        result.changed = changes.changed
        if changes.is_empty:
            result.duration_ms = round((time.monotonic() - started) * 1000, 2)
            return result
        if len(changes.changed) > MAX_CHANGED_FILES:
            return stale("too_many_changes", changes.changed)
        if time.monotonic() > deadline:
            return stale("timeout", changes.changed)

        engine = engine or ParserEngine()
        try:
            try:
                engine.index_workspace(workspace_root, store, clean=False, deadline=deadline)
            except TypeError as exc:
                if "deadline" not in str(exc):
                    raise
                engine.index_workspace(workspace_root, store, clean=False)
        except TimeoutError:
            return stale("timeout", changes.changed)
        if time.monotonic() > deadline:
            return stale("timeout", changes.changed)
        result.refreshed = True
        result.failed = sorted(set(_read_failures(store)) & set(changes.changed))
        result.duration_ms = round((time.monotonic() - started) * 1000, 2)
        _log_refresh(store, result)
        return result
    finally:
        _release_lock(lock_path, token)
