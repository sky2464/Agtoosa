"""Take a whole Agtoosa setup back out of a project (DEV-344).

``survey`` only reads: it lists every file setup added or edited, and what it leaves alone. ``remove`` copies
those files to a backup folder outside the project first, and only then changes anything. Text, hooks, skills
and MCP servers that belong to the user are never touched.
"""

import datetime
import hashlib
import json
import os
import re
import shutil
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import agent_rules as ar
from agtoosa.core.safe_write import same_newlines
from agtoosa.watcher.hooks import HOOK_SCRIPTS, HOOK_SIGNATURE
from agtoosa.workflow import adapters, constitution, hook_guard, intake
from agtoosa.workflow import workflow_skills as ws

STATE = ".agtoosa"
RECORD = Path(STATE) / "setup.json"
MCP_FILE = ".mcp.json"
PLAN = "docs/Master-Plan.md"
DOCS = tuple(f"docs/context/{name}" for name in intake.CONTEXT_FILES) + (PLAN, constitution.PATH.as_posix())
RULES, SKILLS, COMMANDS, GUARD, MCP, HOOKS, CONTEXT, STATE_DIR = (
    "Agent rules", "Skills", "Slash commands", "Claude Code guard", "MCP server", "Git hooks", "Project context", "State")
_BLOCK = re.compile(re.escape(ar.RULES_START_TAG) + r"[\s\S]*?" + re.escape(ar.RULES_END_TAG) + r"[ \t]*\r?\n?")
_HEADERS = sorted({spec["header"].strip() for spec in adapters.PLATFORMS.values()} | {"# Agent Guidelines"} - {""}, key=len)


class OffboardError(RuntimeError):
    pass


@dataclass(frozen=True)
class Item:
    group: str
    path: str
    action: str  # delete | edit | move | unlink
    note: str = ""
    text: Optional[str] = field(default=None, repr=False)

    def to_dict(self) -> Dict[str, str]:
        return {k: v for k, v in asdict(self).items() if k != "text"}


@dataclass
class Survey:
    items: List[Item]
    kept: List[Dict[str, str]]

    def to_dict(self) -> Dict[str, Any]:
        return {"items": [i.to_dict() for i in self.items], "kept": self.kept}


# --- which project documents are still exactly as setup wrote them -------------------------------

def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _recorded(root: Path) -> Dict[str, str]:
    try:
        docs = json.loads((root / RECORD).read_text(encoding="utf-8"))["docs"]
        return docs if isinstance(docs, dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def untouched_docs(root: Path) -> List[str]:
    """Documents that are missing, or that nobody has changed since setup created them."""
    known, blank, out = _recorded(root), None, []
    for rel in DOCS:
        path = root / rel
        if not path.exists():
            out.append(rel)
        elif not path.is_file() or path.is_symlink():
            continue
        elif rel in known:
            if known[rel] == _digest(path):
                out.append(rel)
        else:
            # Set up before the record existed: only an unfilled template counts.
            if blank is None:
                blank = intake.context_texts(root, {})
            if rel in blank and _read(path) == blank[rel]:
                out.append(rel)
    return out


def remember_docs(root: Path, untouched: List[str]) -> None:
    """After setup ran: record the documents that were untouched before it, as they are now."""
    docs = {**_recorded(root), **{rel: _digest(root / rel) for rel in untouched if (root / rel).is_file()}}
    if docs:
        (root / RECORD).parent.mkdir(parents=True, exist_ok=True)
        (root / RECORD).write_text(json.dumps({"docs": docs}, indent=2, sort_keys=True) + "\n", encoding="utf-8")


# --- survey --------------------------------------------------------------------------------------

def _read(path: Path) -> str:
    """The file's text; odd bytes and line endings survive a round trip through ``_put``."""
    return path.read_bytes().decode("utf-8", "surrogateescape")


def _put(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8", "surrogateescape"))


def _without_rules(text: str) -> str:
    """Cut the rules block out; only the blank lines setup put around it change."""
    while (found := _BLOCK.search(text)):
        before, after = text[:found.start()].rstrip(), text[found.end():]
        if after.strip():
            text = f"{before}\n\n{after.lstrip()}" if before else after.lstrip()
        else:
            text = f"{before}\n" if before else ""
    return text


def _only_ours(text: str) -> bool:
    """True when nothing is left but the heading, and the AGENTS.md import, that setup writes."""
    left = text.strip()
    if left.endswith(ar.AGENTS_IMPORT):
        left = left[:-len(ar.AGENTS_IMPORT)].strip()
    return not left or any(re.fullmatch(re.escape(h) + r"(?: \([^\n]*\))?", left) for h in _HEADERS)


class _Surveyor:
    def __init__(self, root: Path):
        self.root = root
        self.items: List[Item] = []
        self.kept: List[Dict[str, str]] = []
        self.seen: set = set()

    def keep(self, path: str, why: str) -> None:
        self.kept.append({"path": path, "why": why})

    def real(self, rel: str) -> Optional[Path]:
        """The file behind ``rel``, once, and only when it is inside the project."""
        path = self.root / rel
        if not path.is_file():
            return None
        real = path.resolve()
        if real in self.seen:
            return None
        self.seen.add(real)
        if not real.is_relative_to(self.root):
            self.keep(rel, "a link to a file outside the project")
            return None
        return real

    def rules(self) -> None:
        for rel in sorted({spec["file"] for spec in adapters.PLATFORMS.values()}):
            linked = (self.root / rel).is_symlink()
            path = self.real(rel)
            if path is None:
                continue
            text = _read(path)
            rel = path.relative_to(self.root).as_posix()
            left = _without_rules(text) if _BLOCK.search(text) else text
            if left == text:
                if ar.RULES_START_TAG in text:
                    self.keep(rel, "the Agtoosa rules block has no end marker; take it out by hand")
                elif text.strip().endswith(ar.AGENTS_IMPORT) and text.strip() != ar.AGENTS_IMPORT and _only_ours(text):
                    self.items.append(Item(RULES, rel, "delete"))
            elif _only_ours(left) and not linked:
                self.items.append(Item(RULES, rel, "delete"))
            else:
                self.items.append(Item(RULES, rel, "edit", "your own text stays", same_newlines(path, left)))

    def workflows(self) -> None:
        for folder in sorted({"/".join(parts) for parts in ws._HOST_DIRS.values()}):
            for path in sorted((self.root / folder).glob("*/SKILL.md")):
                self.managed(SKILLS, path, ws.MANAGED_MARKER)
        for folder, suffix, _fmt in ws.COMMAND_HOSTS.values():
            for path in sorted((self.root / folder).glob(f"*{suffix}")):
                self.managed(COMMANDS, path, ws.COMMAND_MARKER)

    def managed(self, group: str, path: Path, marker: str) -> None:
        rel = path.relative_to(self.root).as_posix()
        if path.is_file() and marker in _read(path) and self.real(rel) is not None:
            self.items.append(Item(group, path.resolve().relative_to(self.root).as_posix(), "delete"))

    def json_file(self, group: str, rel: str, note: str, strip: Any) -> None:
        path = self.real(rel)
        if path is None:
            return
        text = _read(path)
        try:
            data = json.loads(text or "{}")
        except ValueError:
            if "agtoosa" in text:
                self.keep(rel, "not valid JSON; take the agtoosa entry out by hand")
            return
        left = strip(data) if isinstance(data, dict) else None
        if left is None:
            return
        rel = path.relative_to(self.root).as_posix()
        self.items.append(Item(group, rel, "edit", note, same_newlines(path, json.dumps(left, indent=2) + "\n")) if left else Item(group, rel, "delete"))

    def git_hooks(self) -> None:
        if (self.root / ".git").is_file():
            self.keep(".git", "a linked worktree: its git hooks belong to the main checkout, so run this there too")
        for name in HOOK_SCRIPTS:
            rel = f".git/hooks/{name}"
            path = self.root / rel
            if path.is_file() and HOOK_SIGNATURE in _read(path) and self.real(rel) is not None:
                self.items.append(Item(HOOKS, path.resolve().relative_to(self.root).as_posix(), "delete"))

    def documents(self) -> None:
        untouched = untouched_docs(self.root)
        ours = _recorded(self.root)
        for rel in DOCS:
            if not (self.root / rel).is_file():
                continue
            if rel in untouched:
                self.items.append(Item(CONTEXT, rel, "delete", "unchanged since setup"))
            elif rel in ours or (self.root / STATE).exists():
                self.keep(rel, "may hold your own writing")
        specs = self.root / "docs" / "specs"
        if specs.is_dir() and any(specs.iterdir()) and self.items:
            self.keep("docs/specs", "your specs")

    def state(self) -> None:
        path = self.root / STATE
        if path.is_symlink():
            self.items.append(Item(STATE_DIR, STATE, "unlink", "only the link; the folder it points to stays"))
            self.keep(os.readlink(path), "the project's Agtoosa state, kept outside the project")
        elif path.is_dir() and self.root == Path.home().resolve():
            self.keep(STATE, "in your home folder it also serves other projects")
        elif path.is_dir():
            self.items.append(Item(STATE_DIR, STATE, "move", "graph, approvals, evidence and undo history"))


def _without_server(data: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    servers = data.get("mcpServers")
    if not isinstance(servers, dict) or "agtoosa" not in servers:
        return None
    rest = {name: entry for name, entry in servers.items() if name != "agtoosa"}
    left = {key: value for key, value in data.items() if key != "mcpServers"}
    return {**left, "mcpServers": rest} if rest else left


def survey(root: Path) -> Survey:
    """Everything setup added to the project, in the order it would be removed. Changes nothing."""
    s = _Surveyor(Path(root).resolve())
    s.git_hooks()
    s.json_file(GUARD, ".claude/settings.json", "your other settings stay", hook_guard.without_our_hooks)
    s.json_file(MCP, MCP_FILE, "your other servers stay", _without_server)
    s.rules()
    s.workflows()
    s.state()
    s.documents()
    if not s.items:
        return Survey([], [])
    return Survey(s.items, s.kept)


# --- removal -------------------------------------------------------------------------------------

def default_backup_base() -> Path:
    return Path.home() / ".agtoosa" / "removed"


def _prune(folder: Path, root: Path) -> None:
    """Remove folders that are empty now, up to the project itself."""
    while folder != root and folder.is_relative_to(root) and ".git" not in folder.relative_to(root).parts:
        try:
            folder.rmdir()
        except OSError:
            return
        folder = folder.parent


def remove(root: Path, shown: Survey, base: Optional[Path] = None) -> Dict[str, Any]:
    """Back up, then remove what ``shown`` lists. Refuses when the project changed since it was listed."""
    root = Path(root).resolve()
    if survey(root) != shown:
        raise OffboardError("the project changed after the list was made; nothing was removed, so run the command again")
    base = Path(base or default_backup_base()).expanduser().resolve()
    if base.is_relative_to(root):
        raise OffboardError("the backup folder must be outside the project; choose one with --backup-dir")
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = base / f"{root.name or 'project'}-{stamp}"
    files = backup / "files"
    try:
        files.mkdir(parents=True)
        backup.chmod(0o700)
        for item in shown.items:
            if item.action in ("delete", "edit"):
                (files / item.path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(root / item.path, files / item.path)
        (backup / "manifest.json").write_text(json.dumps({"project": str(root), "removed_at": stamp, **shown.to_dict()}, indent=2) + "\n",
                                              encoding="utf-8")
    except OSError as exc:
        raise OffboardError(f"could not write the backup, so nothing was removed: {exc}") from exc

    # State goes last: until then an interrupted run can simply be started again.
    for item in sorted(shown.items, key=lambda i: i.group == STATE_DIR):
        path = root / item.path
        try:
            if item.action == "edit":
                _put(path, item.text or "")
            elif item.action == "move":
                shutil.move(str(path), str(files / item.path))
            else:
                path.unlink()
                _prune(path.parent, root)
        except OSError as exc:
            raise OffboardError(f"stopped at {item.path}: {exc}. The backup is in {backup}; run the command again to finish") from exc
    _prune(root / "docs" / "specs", root)
    return {"backup": str(backup), "files": str(files)}
