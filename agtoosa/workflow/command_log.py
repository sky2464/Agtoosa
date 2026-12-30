"""One structured line per command run, so a failed run stays visible in ``agtoosa doctor`` (DEV-334).

A line holds the command, story, status, duration, engine version and a hash of the options.
It never holds content, file names or secrets. Without ``.agtoosa/`` nothing is written.
"""

import datetime
import hashlib
import json
import time
from pathlib import Path
from typing import Any, Callable, Dict, List

from agtoosa import __version__

JOURNAL = Path(".agtoosa") / "commands.jsonl"
MAX_BYTES = 256_000
STATUS = {0: "ok", 1: "blocked"}


def _write_line(root: Path, entry: Dict[str, Any]) -> None:
    path = root / JOURNAL
    if not path.parent.is_dir():
        return
    try:
        if path.is_file() and path.stat().st_size > MAX_BYTES:
            kept = path.read_text(encoding="utf-8", errors="replace").splitlines()
            path.write_text("\n".join(kept[len(kept) // 2:]) + "\n", encoding="utf-8")
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, sort_keys=True) + "\n")
    except OSError:
        pass  # a full or read-only disk must not change what the command itself reports


def run_noted(root: Path, command: str, story: str, options: Dict[str, Any], fn: Callable[[], int]) -> int:
    """Run ``fn`` and note how it ended. Exit code 0 is ok, 1 is blocked, anything else is an error."""
    started, code = time.monotonic(), 3
    try:
        code = fn()
        return code
    finally:
        digest = hashlib.sha256(json.dumps(options, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:16]
        _write_line(root, {"command": command, "story": story, "status": STATUS.get(code, "error"),
                           "duration_ms": int((time.monotonic() - started) * 1000), "engine": __version__, "inputs": digest,
                           "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})


def failed_commands(root: Path) -> List[Dict[str, Any]]:
    """Commands whose newest run ended in an error, oldest first."""
    newest: Dict[str, Dict[str, Any]] = {}
    try:
        lines = (root / JOURNAL).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if isinstance(entry, dict) and entry.get("command"):
            newest[str(entry["command"])] = entry
    return sorted((e for e in newest.values() if e.get("status") == "error"), key=lambda e: str(e.get("at")))


LOG = JOURNAL


def note_run(root: Path, command: str, started: float, code: int, story: str = "") -> None:
    """Note one finished run (DEV-335). ``started`` comes from ``time.monotonic()``; any non-zero code is an error."""
    _write_line(root, {"command": command, "story": story, "status": "ok" if code == 0 else "error",
                       "duration_ms": int((time.monotonic() - started) * 1000), "engine": __version__, "inputs": "",
                       "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
