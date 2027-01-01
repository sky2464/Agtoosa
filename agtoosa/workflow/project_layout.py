"""Problems in an existing project's files that would make Agtoosa misread it (DEV-379). Read-only."""

import json
import subprocess
from pathlib import Path
from typing import List, Tuple

from agtoosa.core.model import NodeType
from agtoosa.parser.doc_parser import MarkdownDocParser

FOLDERS = ("context", "specs", "archive", "plan")
OWN_HOOK = "agtoosa hook "
OLD_HOOK_MARKS = ("AgToosa", ".claude/hooks/block-dangerous-git.sh")


def unread_specs(root: Path) -> List[str]:
    """Spec files in docs/specs that no story could be read from."""
    parser = MarkdownDocParser()
    folder = Path(root) / "docs" / "specs"
    return [path.name for path in sorted(folder.glob("spec-*.md"))
            if not any(n.node_type == NodeType.STORY for n in parser.parse(path, Path(root))[0])]


def wrong_case(root: Path) -> List[Tuple[str, str]]:
    """Folders git tracks as ``Docs`` or ``docs/Context``. macOS and Windows hide it; Linux and CI do not find them."""
    try:
        with subprocess.Popen(["git", "-C", str(root), "ls-files", "-z", "--", ":(icase)docs/"],
                              stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                              errors="replace") as proc:
            try:
                output, _ = proc.communicate(timeout=30)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
                raise
    except (OSError, subprocess.SubprocessError):
        return []
    found = {}
    for path in output.split("\0") if proc.returncode == 0 else []:
        parts = path.split("/")
        if len(parts) > 1 and parts[0] != "docs":
            found[parts[0]] = "docs"
        if len(parts) > 2 and parts[1].lower() in FOLDERS and parts[1] != parts[1].lower():
            found[f"docs/{parts[1]}"] = f"docs/{parts[1].lower()}"
    return sorted(found.items())


def case_problem(renames: List[Tuple[str, str]]) -> str:
    return "; ".join(f"git tracks {old}/, but Agtoosa reads {new}/, so Linux and CI will not find it" for old, new in renames)


def case_fix(renames: List[Tuple[str, str]]) -> str:
    """Two steps per folder, because a case-only rename does nothing on a file system that ignores case."""
    steps = [f"git mv {old} {new}-rename && git mv {new}-rename {new}" for old, new in renames]
    return "run `" + " && ".join(steps) + "`, then update links to the old name" if steps else ""


def old_claude_hooks(root: Path) -> List[str]:
    """Hook commands an older AgToosa left in .claude/settings.json, shortened."""
    try:
        settings = json.loads((Path(root) / ".claude" / "settings.json").read_text(encoding="utf-8"))
        groups = [(event, entry) for event, entries in settings.get("hooks", {}).items() for entry in entries]
        commands = [(event, str(hook.get("command", ""))) for event, entry in groups for hook in entry.get("hooks", [])]
    except (OSError, ValueError, AttributeError, TypeError):
        return []
    return [f"{event}: {command[:60]}" for event, command in commands
            if not command.startswith(OWN_HOOK) and any(mark in command for mark in OLD_HOOK_MARKS)]
