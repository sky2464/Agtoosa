"""Whether Agtoosa may act on ordinary requests in a project, and what the project still lacks (DEV-410).

The mode is one local file that only deliberate setup or an explicit switch writes. Opening a folder, reading
the mode and inspecting a project never write anything.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import agent_rules as ar
from agtoosa.core import safe_write

CONFIG = Path(".agtoosa") / "autopilot.json"
MODES = ("auto", "guided", "manual", "off")
SKIP = {".git", ".agtoosa", "node_modules", "__pycache__", ".venv", "venv", "dist", "build"}
PRINCIPLE_FILES = ("AGENTS.md", "CLAUDE.md", "docs/context/workflow.md", "docs/context/tech-stack.md",
                   "docs/constitution.md", "CONTRIBUTING.md")
CONVENTIONS = (("pyproject.toml", "Python project"), ("package.json", "Node.js project"), ("go.mod", "Go module"),
               ("Cargo.toml", "Rust crate"), ("tests", "tests live in tests/"))


class AutopilotError(ValueError):
    pass


def mode(root: Path) -> Optional[str]:
    """The project's mode, or None when Autopilot was never enabled. An unreadable setting reads as manual."""
    path = root / CONFIG
    if not path.is_file():
        return None
    try:
        value = json.loads(path.read_text(encoding="utf-8")).get("mode")
    except (OSError, ValueError, AttributeError):
        return "manual"
    return value if value in MODES else "manual"


def set_mode(root: Path, wanted: Optional[str] = None) -> Dict[str, Any]:
    """Enable or switch. Without ``wanted`` an existing choice is kept, and a first activation is ``auto``."""
    if wanted is not None and wanted not in MODES:
        raise AutopilotError(f"mode must be one of: {', '.join(MODES)}")
    before = mode(root)
    now = wanted or before or "auto"
    if now != before:
        safe_write.write(root / CONFIG, json.dumps({"mode": now}) + "\n", root=root, label="autopilot mode", journal=False)
    return {"mode": now, "changed": now != before, "previous": before}


def acts_unasked(root: Path) -> bool:
    return mode(root) in ("auto", "guided")


def project_kind(root: Path) -> str:
    """``managed`` (already set up), ``existing`` (has files of its own) or ``empty``."""
    if (root / ".agtoosa").is_dir():
        return "managed"
    if root.is_dir() and any(p.name not in SKIP and not p.name.startswith(".") for p in root.iterdir()):
        return "existing"
    return "empty"


def principles(root: Path) -> List[Dict[str, str]]:
    """Written principles first, as requirements; what the files merely suggest comes after, as suggestions."""
    written = [{"source": rel, "authority": "explicit"} for rel in PRINCIPLE_FILES if (root / rel).is_file()]
    seen = [{"source": name, "authority": "suggestion", "convention": text}
            for name, text in CONVENTIONS if (root / name).exists()]
    return written + seen


def missing_foundations(root: Path, host: str = "agents") -> List[str]:
    """Only what is absent for this host. Planning documents are never listed: a small edit does not need one."""
    missing = []
    if not (root / ".agtoosa" / "graph.db").is_file():
        missing.append("graph")
    if not any(p["authority"] == "explicit" for p in principles(root)):
        missing.append("principles")
    rel = ar.RULE_FILES.get(host) or (".cursor/rules/agtoosa.mdc" if host == "cursor" else ar.RULE_FILES["agents"])
    path = root / rel
    if not path.is_file() or ar.RULES_START_TAG not in path.read_text(encoding="utf-8", errors="ignore"):
        missing.append(f"rules:{rel}")
    return missing
