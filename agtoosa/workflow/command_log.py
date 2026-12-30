"""One structured line per run of a file-exchange command, for ``agtoosa doctor`` (DEV-335).

Each line holds the command, story, status, duration and engine version. It never holds arguments, file content or
messages. Nothing is written in a folder Agtoosa does not manage yet, and a log that cannot be written is skipped.
"""

import datetime
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from agtoosa import __version__

LOG = Path(".agtoosa") / "commands.jsonl"
KEEP = 200


def note_run(root: Path, command: str, started: float, code: int, story: str = "") -> None:
    """Append one line. ``started`` comes from ``time.monotonic()``; exit code 0 is ok, anything else failed."""
    if not (root / ".agtoosa").is_dir():
        return
    row = {"at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "command": command,
           "story": story, "status": "ok" if code == 0 else "failed", "duration_ms": round((time.monotonic() - started) * 1000),
           "agtoosa_version": __version__}
    path = root / LOG
    try:
        kept = path.read_text(encoding="utf-8", errors="replace").splitlines()[-(KEEP - 1):] if path.is_file() else []
        path.write_text("\n".join(kept + [json.dumps(row, sort_keys=True)]) + "\n", encoding="utf-8")
    except OSError:
        return


def last_failures(root: Path) -> List[Dict[str, Any]]:
    """The commands whose newest recorded run failed."""
    try:
        lines = (root / LOG).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    newest: Dict[str, Dict[str, Any]] = {}
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and isinstance(row.get("command"), str):
            newest[row["command"]] = row
    return [row for _, row in sorted(newest.items()) if row.get("status") == "failed"]
