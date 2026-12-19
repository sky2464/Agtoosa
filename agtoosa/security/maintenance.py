"""Protect framework files with a maintenance mode (DEV-185).

Files AgToosa installs and manages (hooks, workflow skills, adapter rule files, policy) are protected
from agent edits by the hook guard. A person can open a time-limited maintenance window; it expires on
its own. The window file itself is protected state, and only a person at an interactive terminal can
open it.
"""

import datetime
import fnmatch
import json
from pathlib import Path
from typing import Any, Dict, Optional

from agtoosa.security import approvals

STATE = Path(".agtoosa") / "maintenance.json"
DEFAULT_MINUTES = 60
MAX_MINUTES = 8 * 60
FRAMEWORK_GLOBS = [
    ".claude/skills/agtoosa-*/**", ".claude/skills/ag-*/**", ".claude/skills/agi-*/**", ".claude/commands/agtoosa-*.md",
    ".agents/skills/agtoosa-*/**", ".agents/skills/ag-*/**", ".agents/skills/agi-*/**",
    ".opencode/skills/agtoosa-*/**", ".opencode/skills/ag-*/**", ".opencode/skills/agi-*/**",
    ".cursor/rules/agtoosa.mdc", ".windsurfrules", ".github/copilot-instructions.md",
    ".claude/settings.json", ".claude/settings.local.json",
    ".agtoosa/hooks/**", ".agtoosa/structure.yml", ".agtoosa/skills.yml", ".agtoosa/evidence.yml", "docs/constitution.md",
]


class MaintenanceError(ValueError):
    pass


def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc)


def status(root: Path, now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    now = now or _now()
    path = root / STATE
    if not path.is_file():
        return {"open": False, "reason": "", "until": None}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        until = datetime.datetime.fromisoformat(data["until"])
    except (OSError, ValueError, KeyError):
        return {"open": False, "reason": "", "until": None, "damaged": True}  # damaged state closes the window
    return {"open": until > now, "reason": data.get("reason", ""), "until": data["until"], "by": data.get("by", "")}


def open_window(root: Path, minutes: int, reason: str, by: str = "") -> Dict[str, Any]:
    try:
        approvals.require_human()
    except approvals.ApprovalError as exc:
        raise MaintenanceError(str(exc)) from exc
    reason = " ".join(reason.split())
    if not reason:
        raise MaintenanceError("a reason is required")
    if not 1 <= minutes <= MAX_MINUTES:
        raise MaintenanceError(f"minutes must be between 1 and {MAX_MINUTES}")
    until = (_now() + datetime.timedelta(minutes=minutes)).isoformat()
    path = root / STATE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"until": until, "reason": reason, "by": by}) + "\n", encoding="utf-8")
    return {"open": True, "until": until, "reason": reason}


def close_window(root: Path) -> Dict[str, Any]:
    try:
        approvals.require_human()
    except approvals.ApprovalError as exc:
        raise MaintenanceError(str(exc)) from exc
    (root / STATE).unlink(missing_ok=True)
    return {"open": False}


def is_framework_file(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    return any(fnmatch.fnmatch(rel, g) for g in FRAMEWORK_GLOBS)


def blocks(root: Path, rel: str) -> bool:
    """True when an agent write to ``rel`` must be refused."""
    return is_framework_file(rel) and not status(root)["open"]
