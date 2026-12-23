"""Local task measurements: duration, model tokens, changed files and pack hit share (DEV-289).

Each finished task appends one JSON line under ``.agtoosa/metrics/runs.jsonl`` with the story,
task, time, commit id, counts and workspace-relative paths only. A value that cannot be read is
stored as ``None`` (JSON null, shown as unknown), never as zero.

The same records feed the context re-ranker through :func:`feedback`.
"""

import datetime
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

STORE = Path(".agtoosa") / "metrics" / "runs.jsonl"
CITATION = re.compile(r"\[src:\s*([^\s:\]]+)")


def _number(value: Any, kind: type) -> Optional[Any]:
    if value is None or isinstance(value, bool):
        return None
    try:
        return kind(value)
    except (TypeError, ValueError):
        return None


def _paths(values: Any) -> Optional[List[str]]:
    if values is None or isinstance(values, (str, bytes)):
        return None
    try:
        return sorted(dict.fromkeys(str(v).replace("\\", "/") for v in values))
    except TypeError:
        return None


def pack_files_from_pack(pack: Optional[str]) -> Optional[List[str]]:
    """Workspace-relative files cited in a context pack, or None when no pack was read."""
    if pack is None:
        return None
    return sorted(set(CITATION.findall(str(pack))))


def pack_hit_share(changed_files: Optional[List[str]], pack_files: Optional[List[str]]) -> Optional[float]:
    """Share of changed files that were in the pack; unknown when either side is unreadable."""
    if changed_files is None or pack_files is None or not changed_files:
        return None
    changed = set(changed_files)
    return round(len(changed & set(pack_files)) / len(changed), 4)


def record_task(root: Path, story: str, task: str, *, duration_seconds: Any = None,
                model_tokens: Any = None, changed_files: Any = None, pack_files: Any = None,
                commit: Optional[str] = None, read_after: Any = None, edited_outside: Any = None,
                source: str = "", now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """Append one measurement record for a finished task and return it."""
    root = Path(root)
    changed = _paths(changed_files)
    pack = _paths(pack_files)
    outside = _paths(edited_outside)
    if outside is None and changed is not None and pack is not None:
        outside = sorted(set(changed) - set(pack))
    timestamp = (now or datetime.datetime.now(datetime.timezone.utc)).astimezone(datetime.timezone.utc)
    record = {
        "story": str(story),
        "task": str(task),
        "at": timestamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "commit": str(commit) if commit else None,
        "source": source or None,
        "duration_seconds": _number(duration_seconds, float),
        "model_tokens": _number(model_tokens, int),
        "changed_files": changed,
        "pack_files": pack,
        "pack_hit_share": pack_hit_share(changed, pack),
        "read_after": _paths(read_after),
        "edited_outside": outside,
    }
    path = root / STORE
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, sort_keys=True) + "\n")
    return record


def load(root: Path) -> List[Dict[str, Any]]:
    """All readable measurement records; damaged lines are skipped."""
    path = Path(root) / STORE
    if not path.is_file():
        return []
    out: List[Dict[str, Any]] = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def feedback(root: Path) -> List[Dict[str, List[str]]]:
    """Records shaped for ``rerank_by_feedback``: read_after and edited_outside lists only."""
    out = []
    for row in load(root):
        read_after = row.get("read_after") if isinstance(row.get("read_after"), list) else []
        edited_outside = row.get("edited_outside") if isinstance(row.get("edited_outside"), list) else []
        out.append({"read_after": list(read_after), "edited_outside": list(edited_outside)})
    return out


def display(value: Any, suffix: str = "") -> str:
    """A measured value or the word unknown; never a zero substituted for missing data."""
    if value is None:
        return "unknown"
    if isinstance(value, float):
        return f"{round(value * 100, 1)}%" if suffix == "%" else f"{value:g}{suffix}"
    return f"{value}{suffix}"
