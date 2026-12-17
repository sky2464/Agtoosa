"""Multi-project workspace: adopt apps and propagate updates (DEV-188). The home directory is a parameter."""

from pathlib import Path
from typing import Any, Dict, List

from agtoosa.workflow import adapters as ad
from agtoosa.workflow import start as st


class WorkspaceError(ValueError):
    pass


def adopt(home: Path, path: Path, name: str = "") -> str:
    path = path.resolve()
    if not path.is_dir():
        raise WorkspaceError(f"{path} is not a folder")
    if not (path / ".git").exists():
        raise WorkspaceError(f"{path} is not a git repository")
    name = name or path.name
    st.remember(home, name, path)
    return name


def statuses(home: Path) -> List[Dict[str, Any]]:
    out = []
    for name, p in st.projects(home).items():
        root = Path(p)
        files = {pid: spec["file"] for pid, spec in ad.PLATFORMS.items()}
        have = sorted({f for f in files.values() if (root / f).is_file() and "AGTOOSA_AGENT_RULES_START" in (root / f).read_text(encoding="utf-8", errors="replace")})
        out.append({"project": name, "path": p, "exists": root.is_dir(), "has_state": (root / ".agtoosa").exists(), "adapter_files": have})
    return out


def propagate(home: Path, apply: bool = False) -> List[Dict[str, Any]]:
    """Refresh the managed rules block in the adapter files each project already has. Dry run unless ``apply``."""
    plan = []
    for s in statuses(home):
        if not s["exists"] or not s["adapter_files"]:
            plan.append({"project": s["project"], "action": "skip", "reason": "missing folder" if not s["exists"] else "no adapter files yet"})
            continue
        platforms = sorted({pid for pid, spec in ad.PLATFORMS.items() if spec["file"] in s["adapter_files"]})
        first = platforms[:]
        plan.append({"project": s["project"], "action": "update", "platforms": first})
        if apply:
            ad.install(Path(s["path"]), platforms)
    return plan
