"""``agtoosa uninstall``: the project by default; the home folder and the tool only when asked (DEV-407).

``plan`` only reads. ``run`` removes in a fixed order, project, then home folder, then the tool, and
stops at the first step that fails, so the tool is only removed once everything else is gone.
"""

import datetime
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from agtoosa.workflow import global_install as gi
from agtoosa.workflow import offboard as ob
from agtoosa.workflow import other_copies as oc

GLOBAL, TOOL = "global", "tool"


class UninstallError(RuntimeError):
    pass


@dataclass
class Plan:
    root: Path
    home: Path
    scope: frozenset
    project: ob.Survey
    global_files: List[str] = field(default_factory=list)
    tool: Optional[str] = None
    tool_runs: bool = False

    @property
    def empty(self) -> bool:
        return not self.project.items and not self.global_files and not self.tool

    def to_dict(self) -> Dict[str, Any]:
        return {"project": self.project.to_dict(), "global": {"home": str(self.home), "files": self.global_files},
                "tool": {"command": self.tool, "runs": self.tool_runs} if self.tool else None}


def scope_of(global_: bool = False, tool: bool = False, all_: bool = False) -> frozenset:
    """``--all`` is exactly ``--global --tool``; the order of flags never matters."""
    return frozenset(name for name, on in ((GLOBAL, global_ or all_), (TOOL, tool or all_)) if on)


def plan(root: Path, home: Path, scope: Iterable[str] = (), *, command: Optional[Path] = None,
         windows: Optional[bool] = None) -> Plan:
    """What would be removed. Changes nothing."""
    scope = frozenset(scope)
    root, home = Path(root).resolve(), Path(home).expanduser().resolve()
    out = Plan(root, home, scope, ob.survey(root))
    if GLOBAL in scope:
        out.global_files = gi.managed_files(home)
    if TOOL in scope:
        out.tool = oc.removal_command(command or oc.running_command(), windows)
        out.tool_runs = oc.runnable(out.tool, windows)
    return out


def _backup_home(home: Path, files: List[str], base: Path) -> Path:
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = base / f"home-{stamp}" / "files"
    try:
        for rel in files:
            (backup / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(home / rel, backup / rel)
    except OSError as exc:
        raise UninstallError(f"could not back up the home folder files, so they were not changed: {exc}") from exc
    return backup.parent


def run(shown: Plan, backup_base: Optional[Path] = None,
        runner: Callable[..., Any] = subprocess.run) -> Dict[str, Any]:
    """Remove what ``shown`` lists, in order. Refuses when anything changed since it was listed."""
    fresh = plan(shown.root, shown.home, shown.scope)
    if fresh.project != shown.project or fresh.global_files != shown.global_files:
        raise UninstallError("something changed after the list was made; nothing was removed, so run the command again")
    result: Dict[str, Any] = {"project": None, "global": None, "tool": None}
    if shown.project.items:
        try:
            result["project"] = ob.remove(shown.root, shown.project, backup_base)
        except ob.OffboardError as exc:
            raise UninstallError(str(exc)) from exc
    if shown.global_files:
        base = Path(backup_base or ob.default_backup_base()).expanduser().resolve()
        backup = _backup_home(shown.home, shown.global_files, base)
        result["global"] = {"backup": str(backup), "removed": gi.uninstall(shown.home)}
    if shown.tool:
        if not shown.tool_runs:
            result["tool"] = {"command": shown.tool, "ran": False}
        else:
            done = runner(shown.tool.split(), capture_output=True, text=True)
            if done.returncode:
                detail = (getattr(done, "stderr", "") or "").strip()
                raise UninstallError(f"`{shown.tool}` failed{': ' + detail if detail else ''}. "
                                     "The project and home folder steps already finished; run it yourself to finish")
            result["tool"] = {"command": shown.tool, "ran": True}
    return result
