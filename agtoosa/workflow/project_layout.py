"""Problems in an existing project's files that would make Agtoosa misread it (DEV-379). Read-only."""

import json
import subprocess
from pathlib import Path
from typing import List, Optional, Tuple

from agtoosa.core.model import NodeType
from agtoosa.parser.doc_parser import MarkdownDocParser

FOLDERS = ("context", "specs", "archive", "plan")
OWN_HOOK = "agtoosa hook "
OLD_HOOK_MARKS = ("AgToosa", "hooks/block-dangerous-git.sh")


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


SKIPPED = {"legacy", "legacy-agtoosa", "archive", "fixtures", ".agtoosa", ".git", "node_modules", ".venv"}
MAX_TEXT = 1024 * 1024


def text_files(root: Path) -> Tuple[List[Path], int]:
    """Tracked files that may hold text (every file without Git), and how many were too big to read."""
    root = Path(root)
    names = []
    if (root / ".git").exists():
        done = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], capture_output=True, timeout=30)
        if done.returncode:
            raise ValueError("git ls-files failed")
        names = [root / name for name in done.stdout.decode("utf-8", "surrogateescape").split("\0") if name]
    else:
        names = sorted(root.rglob("*"))
    found, skipped = [], 0
    for path in names:
        if SKIPPED & {part.lower() for part in path.relative_to(root).parts[:-1]} or path.is_symlink() or not path.is_file():
            continue
        if not path.resolve().is_relative_to(root.resolve()):
            continue
        if path.stat().st_size > MAX_TEXT:
            skipped += 1
        else:
            found.append(path)
    return found, skipped


def read_text(path: Path) -> Optional[str]:
    """The exact text, or None for a binary file."""
    data = path.read_bytes()
    try:
        return None if b"\0" in data else data.decode("utf-8")
    except UnicodeDecodeError:
        return None
