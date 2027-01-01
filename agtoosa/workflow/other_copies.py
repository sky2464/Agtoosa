"""Name the other AgToosa copies on a machine, without changing any of them (DEV-300).

An older copy earlier on PATH, or a pipx environment whose Python is gone, can be mistaken for the
current install. ``agtoosa version`` (which both installers run) prints each one with the command
that removes it. Nothing here deletes anything.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Mapping, Optional

VERSION_TEXT = re.compile(r"\b\d+\.\d+(?:\.\d+)?[\w.+-]*")
WINDOWS_NAMES = ("agtoosa.exe", "agtoosa.cmd", "agtoosa.bat")


def _posix_text(path: Path) -> str:
    return str(path).replace("\\", "/")


def _is_running_copy(found: Path, argv0: str, prefix: str, base_prefix: str) -> bool:
    """True when ``found`` starts the same install as the current process."""
    target = found.resolve()
    if argv0:
        mine = Path(argv0).resolve()
        # Windows launchers drop ".exe" from argv[0].
        if target == mine or (target.suffix.lower() == ".exe" and target.with_suffix("") == mine):
            return True
    if prefix == base_prefix:
        return False  # A system Python: its prefix holds unrelated programs too.
    env = Path(prefix).resolve()
    if env in target.parents:
        return True
    if target.suffix.lower() in (".cmd", ".bat"):
        try:
            return str(env).lower() in target.read_text(encoding="utf-8", errors="ignore").lower()
        except OSError:
            return False
    return False


def _reported_version(command: Path) -> str:
    try:
        done = subprocess.run([str(command), "--version"], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=10, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    match = VERSION_TEXT.search(done.stdout or "") if done.returncode == 0 else None
    return match.group(0) if match else "unknown"


def _script_python(command: Path) -> Optional[str]:
    """The interpreter named by a console script's first line, if it has one."""
    try:
        with command.open("rb") as handle:
            first = handle.readline(512).decode("utf-8", errors="ignore").strip()
    except OSError:
        return None
    if first.startswith("#!") and "python" in first and "/env " not in first:
        return first[2:].strip()
    return None


def _removal_command(command: Path, windows: bool) -> str:
    """The command a person can run to remove the copy behind ``command``."""
    target = command.resolve()
    where = _posix_text(target).lower()
    delete = "Remove-Item" if windows else "rm"
    if "/cellar/agtoosa/" in where:
        return "brew uninstall agtoosa"
    if "/uv/tools/agtoosa/" in where:
        return "uv tool uninstall agtoosa"
    if "/pipx/venvs/agtoosa/" in where:
        return "pipx uninstall agtoosa"
    if "/.agtoosa/venv/" in where:
        venv = next(p for p in target.parents if p.name == "venv" and p.parent.name == ".agtoosa")
        tree = f'Remove-Item -Recurse -Force "{venv}"' if windows else f'rm -rf "{venv}"'
        return tree if target == command else f'{tree} ; {delete} "{command}"'
    python = _script_python(target)
    if python:
        return f'"{python}" -m pip uninstall agtoosa'
    return f'{delete} "{command}"'


# Package managers that remove their own copy cleanly; anything else is only printed (DEV-407).
RUNNABLE_REMOVALS = frozenset({"brew uninstall agtoosa", "uv tool uninstall agtoosa", "pipx uninstall agtoosa"})


def removal_command(command: Path, windows: Optional[bool] = None) -> str:
    """The command that removes the copy behind ``command`` (DEV-407)."""
    return _removal_command(Path(command), os.name == "nt" if windows is None else windows)


def runnable(command: str, windows: Optional[bool] = None) -> bool:
    """Whether AgToosa may run ``command`` itself: a known package manager, and never on Windows,
    where the running program is locked (DEV-407)."""
    windows = os.name == "nt" if windows is None else windows
    return not windows and command in RUNNABLE_REMOVALS


def running_command(argv0: Optional[str] = None) -> Path:
    """The ``agtoosa`` command this process was started from."""
    argv0 = argv0 or (sys.executable if getattr(sys, "frozen", False) else sys.argv[0])
    found = Path(argv0)
    if found.name == "agtoosa" and found.is_file():
        return found
    candidate = Path(sys.prefix) / ("Scripts" if os.name == "nt" else "bin") / ("agtoosa.exe" if os.name == "nt" else "agtoosa")
    return candidate


def _pipx_homes(env: Mapping[str, str], home: Path) -> List[Path]:
    homes = [Path(env["PIPX_HOME"])] if env.get("PIPX_HOME") else []
    homes += [home / ".local" / "pipx", home / ".local" / "share" / "pipx",
              home / "Library" / "Application Support" / "pipx", home / "pipx"]
    if env.get("LOCALAPPDATA"):
        homes.append(Path(env["LOCALAPPDATA"]) / "pipx" / "pipx")
    return homes


def _broken_pipx_installs(env: Mapping[str, str], home: Path, windows: bool) -> List[Dict[str, object]]:
    found: List[Dict[str, object]] = []
    seen = set()
    for pipx_home in _pipx_homes(env, home):
        venv = pipx_home / "venvs" / "agtoosa"
        if not os.path.isdir(venv) or venv.resolve() in seen:
            continue
        seen.add(venv.resolve())
        python = venv / ("Scripts/python.exe" if windows else "bin/python")
        try:
            works = subprocess.run([str(python), "-c", ""], capture_output=True, timeout=10).returncode == 0
        except (OSError, subprocess.SubprocessError):
            works = False
        if works:
            continue
        version = "unknown"
        for info in sorted(venv.glob("**/agtoosa-*.dist-info")):
            version = info.name[len("agtoosa-"):-len(".dist-info")]
        remove = f'Remove-Item -Recurse -Force "{venv}"' if windows else f'rm -rf "{venv}"'
        found.append({"path": str(venv), "version": version, "broken": True, "first_on_path": False,
                      "remove": remove})
    return found


def find_other_copies(env: Optional[Mapping[str, str]] = None, home: Optional[Path] = None,
                      argv0: Optional[str] = None, prefix: Optional[str] = None,
                      base_prefix: Optional[str] = None,
                      windows: Optional[bool] = None) -> List[Dict[str, object]]:
    """Other ``agtoosa`` commands on PATH plus broken pipx installs. Reads only."""
    env = os.environ if env is None else env
    home = Path.home() if home is None else home
    if argv0 is None:
        argv0 = sys.executable if getattr(sys, "frozen", False) else sys.argv[0]
    prefix = sys.prefix if prefix is None else prefix
    base_prefix = sys.base_prefix if base_prefix is None else base_prefix
    windows = os.name == "nt" if windows is None else windows

    broken = _broken_pipx_installs(env, home, windows)
    broken_dirs = [Path(str(item["path"])).resolve() for item in broken]
    others: List[Dict[str, object]] = []
    seen = set()
    first = True
    for entry in env.get("PATH", "").split(os.pathsep):
        # Relative entries depend on the current folder, so nothing there is run.
        if not entry or not os.path.isabs(entry):
            continue
        for name in WINDOWS_NAMES if windows else ("agtoosa",):
            command = Path(entry) / name
            if not os.path.isfile(command) or not (windows or os.access(command, os.X_OK)):
                continue
            is_first, first = first, False
            target = command.resolve()
            if target in seen:
                continue
            seen.add(target)
            if _is_running_copy(command, argv0, prefix, base_prefix):
                continue
            if any(root in target.parents for root in broken_dirs):
                continue
            others.append({"path": str(command), "version": _reported_version(command), "broken": False,
                           "first_on_path": is_first, "remove": _removal_command(command, windows)})
    return others + broken


def format_copy_warnings(copies: List[Dict[str, object]]) -> List[str]:
    """Plain warning lines for the terminal; empty when there is nothing to report."""
    if not copies:
        return []
    lines = ["⚠️  Other AgToosa copies found (nothing was removed):"]
    for item in copies:
        note = ""
        if item["broken"]:
            note = " (broken: its Python no longer runs)"
        elif item["first_on_path"]:
            note = " (first on PATH, so typing 'agtoosa' runs this one)"
        lines.append(f"   • {item['path']}  version {item['version']}{note}")
        lines.append(f"     Remove it with: {item['remove']}")
    return lines
