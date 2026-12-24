"""Read-only audit of the instruction files agents load (DEV-304).

Reports an AGENTS.md that CLAUDE.md hides, long files, duplicate or contradicting entries, ``@`` imports
that point nowhere and backticked paths that do not exist. It never changes a file.
"""

import os
import re
from pathlib import Path
from typing import Dict, List, Tuple

from agtoosa.core import agent_rules as ar
from agtoosa.workflow import agent_memory as am

MAX_LINES = 200
CLAUDE_FILES = ("CLAUDE.md", ".claude/CLAUDE.md", "CLAUDE.local.md")
OTHER_FILES = ("AGENTS.md", "GEMINI.md", ".windsurfrules", ".github/copilot-instructions.md")
RULE_DIRS = (".claude/rules", ".cursor/rules")
SKIP_DIRS = {".git", ".agtoosa", ".venv", "venv", "node_modules", "build", "dist", "__pycache__"}

_FENCE = re.compile(r"```.*?```", re.DOTALL)
_SPAN = re.compile(r"`([^`\n]+)`")
_IMPORT = re.compile(r"(?<![\w`.])@((?:~/|\.{1,2}/)?[\w.\-/]+)")
_IMPORT_SUFFIXES = (".md", ".mdc", ".txt", ".json", ".yml", ".yaml", ".toml")
_PATH = re.compile(r"^\.?[\w\-][\w.\-]*(?:/[\w.\-]+)*/(?:[\w\-][\w.\-]*\.[A-Za-z0-9]{1,8})?$")


def instruction_files(root: Path) -> List[str]:
    found = [name for name in CLAUDE_FILES + OTHER_FILES if (root / name).is_file()]
    for folder in RULE_DIRS:
        base = root / folder
        if base.is_dir():
            found += sorted(p.relative_to(root).as_posix() for p in base.rglob("*.md*") if p.is_file())
    return found


def _prose(text: str) -> str:
    """The file without the managed Agtoosa block, code fences or HTML comments."""
    start, end = text.find(ar.RULES_START_TAG), text.find(ar.RULES_END_TAG)
    if start != -1 and end >= start:
        text = text[:start] + text[end + len(ar.RULES_END_TAG):]
    return re.sub(r"<!--.*?-->", "", _FENCE.sub("", text), flags=re.DOTALL)


def _directories(root: Path) -> List[str]:
    out = []
    for current, dirs, _ in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        rel = Path(current).relative_to(root).as_posix()
        out.append("" if rel == "." else rel)
    return out


def _exists(root: Path, base: Path, token: str, directories: List[str]) -> bool:
    """True when the path resolves from the root, the file's folder, or any folder of the workspace."""
    if (root / token).exists() or (base / token).exists():
        return True
    return any(d and (root / d / token).exists() for d in directories)


def _shadowed(root: Path) -> List[Dict[str, str]]:
    claude = [name for name in CLAUDE_FILES if (root / name).is_file()]
    if not claude or not (root / "AGENTS.md").is_file() or any(ar.imports_agents(root / n) for n in claude):
        return []
    return [{"kind": "shadowed", "file": "AGENTS.md",
             "text": f"AGENTS.md is not imported by {claude[0]}, so Claude Code does not load it; add `{ar.AGENTS_IMPORT}`"}]


def _entry_problems(items: List[Tuple[str, int, str]]) -> List[Dict[str, str]]:
    """Duplicates and contradictions across the files Claude Code loads together."""
    numbered = [(i, text) for i, (_, _, text) in enumerate(items)]
    out = []
    for problem in am.find_duplicates(numbered) + am.find_conflicts(numbered):
        first, second = (items[i] for i in problem["lines"])
        where = f"{first[0]}:{first[1]} and {second[0]}:{second[1]}"
        label = "duplicate entry" if problem["kind"] == "duplicate" else "contradiction"
        out.append({"kind": problem["kind"], "file": second[0], "text": f"{label} at {where}: {second[2]}"})
    return out


def audit(root: Path) -> List[Dict[str, str]]:
    root = root.resolve()
    problems = _shadowed(root)
    loaded_together: List[Tuple[str, int, str]] = []
    agents_loaded = not problems
    directories: List[str] = []
    for name in instruction_files(root):
        path = root / name
        text = path.read_text(encoding="utf-8", errors="ignore")
        total = len(text.splitlines())
        if total > MAX_LINES:
            problems.append({"kind": "size", "file": name, "text": f"{name} has {total} lines (aim for {MAX_LINES} or fewer)"})
        prose = _prose(text)
        # Keep original line numbers: find each entry's text again in the untouched file.
        lines = text.split("\n")
        items, cursor = [], 0
        for _, entry in am.entries(prose):
            while cursor < len(lines) and entry not in lines[cursor]:
                cursor += 1
            items.append((name, cursor + 1, entry))
            cursor += 1
        if name in CLAUDE_FILES or name.startswith(".claude/") or (name == "AGENTS.md" and agents_loaded):
            loaded_together += items
        else:
            problems += _entry_problems(items)
        for token in _IMPORT.findall(_SPAN.sub("", prose)):
            token = token.rstrip(".")
            if not (token.startswith(("~/", "./", "../")) or token.lower().endswith(_IMPORT_SUFFIXES)):
                continue
            target = Path(token).expanduser() if token.startswith("~/") else path.parent / token
            if not target.exists():
                problems.append({"kind": "import", "file": name, "text": f"{name} imports missing file @{token}"})
        for token in _SPAN.findall(prose):
            if "/" not in token or not _PATH.match(token) or token.split("/")[0] in SKIP_DIRS:
                continue
            directories = directories or _directories(root)
            if not _exists(root, path.parent, token, directories):
                problems.append({"kind": "path", "file": name, "text": f"{name} names missing path `{token}`"})
    return problems + _entry_problems(loaded_together)
