"""Every ``agtoosa setup`` run can be taken back, byte for byte (DEV-337).

``recording`` copies each file setup may write to ``.agtoosa/setup-transactions/<id>/`` before the first
write and notes what setup left behind after every step. ``recover`` puts the earlier files back. It refuses
when a file no longer looks the way setup left it, because someone edited it since.
"""

import contextlib
import datetime
import hashlib
import json
import os
import shutil
from pathlib import Path, PurePosixPath
from typing import Any, Dict, Iterator, List, Optional, Set

from agtoosa.core import agent_rules as ar
from agtoosa.core import safe_write
from agtoosa.watcher.hooks import HOOK_SCRIPTS
from agtoosa.workflow import offboard
from agtoosa.workflow import workflow_skills as ws

FOLDER = Path(".agtoosa") / "setup-transactions"
KEEP = 20
PARTS = ("rules", "skills", "guard", "hooks")
CURSOR_RULES = ".cursor/rules/agtoosa.mdc"
GUARD_FILE = ".claude/settings.json"
DONE, STOPPED, UNFINISHED = "done", "stopped", "unfinished"


class SetupTransactionError(RuntimeError):
    pass


# --- what setup writes ---------------------------------------------------------------------------

def _rule_files(target: str) -> List[str]:
    files = {**ar.RULE_FILES, "opencode": ar.RULE_FILES["agents"], "cursor": CURSOR_RULES}
    return sorted(set(files.values())) if target == "all" else [files[target]] if target in files else []


def _workflow_folders(target: str) -> List[str]:
    """The folders that hold skills and slash commands for ``target``."""
    skills = {host: "/".join(parts) for host, parts in ws._HOST_DIRS.items()}
    commands = {host: spec[0].as_posix() for host, spec in ws.COMMAND_HOSTS.items()}
    if target == "all":
        return sorted({*skills.values(), *commands.values()})
    return sorted({folders[target] for folders in (skills, commands) if target in folders})


def _managed(root: Path, group: str) -> List[str]:
    return [item.path for item in offboard.survey(root).items if item.group == group and item.action == "delete"]


def _may_write(root: Path) -> List[str]:
    """Every file any setup run could create, change or remove."""
    known = [*_rule_files("all"), GUARD_FILE]
    if (root / ".git").is_dir():
        known += [f".git/hooks/{name}" for name in HOOK_SCRIPTS]
    names = [w.name for w in (*ws.WORKFLOWS, *ws.OPTIONAL_WORKFLOWS)]
    known += [f"{'/'.join(parts)}/{name}/SKILL.md" for parts in ws._HOST_DIRS.values() for name in names]
    known += [f"{folder.as_posix()}/{name}{suffix}" for folder, suffix, _fmt in ws.COMMAND_HOSTS.values() for name in names]
    return sorted({*known, *_managed(root, offboard.SKILLS), *_managed(root, offboard.COMMANDS)})


def clear_own_rules(root: Path, target: str) -> List[str]:
    """Before a clean reinstall: drop rule files that hold nothing but Agtoosa's own text."""
    ours = [rel for rel in _managed(root, offboard.RULES) if rel in _rule_files(target)]
    for rel in ours:
        (root / rel).unlink()
    return ours


def clear_leftovers(root: Path, target: str, installed: List[str]) -> List[str]:
    """After a clean reinstall: drop managed skills and commands this version no longer installs."""
    keep = {Path(path).resolve() for path in installed}
    folders = [PurePosixPath(folder) for folder in _workflow_folders(target)]
    gone = []
    for rel in [*_managed(root, offboard.SKILLS), *_managed(root, offboard.COMMANDS)]:
        path = root / rel
        if path.resolve() in keep or not any(folder in PurePosixPath(rel).parents for folder in folders):
            continue
        path.unlink()
        if path.name == "SKILL.md" and not any(path.parent.iterdir()):
            path.parent.rmdir()
        gone.append(rel)
    return gone


# --- recording -----------------------------------------------------------------------------------

def _digest(path: Path) -> Optional[str]:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None


def _undo_ids(root: Path) -> Set[str]:
    base = root / safe_write.UNDO_DIR
    return {p.name for p in base.iterdir()} if base.is_dir() else set()


class Transaction:
    """One setup run: the files as they were, and as each finished step left them."""

    def __init__(self, root: Path):
        self.root = Path(root).resolve()
        self.id = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        self.folder = self.root / FOLDER / self.id
        self.state = UNFINISHED
        self.undo_before = _undo_ids(self.root)
        self.files: Dict[str, Dict[str, Any]] = {}
        self.new_folders: List[str] = []

    def open(self) -> None:
        folders = set()
        self.folder.mkdir(parents=True)
        for rel in _may_write(self.root):
            real = (self.root / rel).resolve()
            if real.is_relative_to(self.root):
                rel = real.relative_to(self.root).as_posix()  # through a link such as CLAUDE.md -> AGENTS.md
            path = self.root / rel
            self.files[rel] = {"before": _digest(path)}
            if path.is_file():
                (self.folder / "backup" / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, self.folder / "backup" / rel)
            folders.update(p for p in path.parents if p != self.root and p.is_relative_to(self.root) and not p.exists())
        self.new_folders = [p.relative_to(self.root).as_posix() for p in sorted(folders, key=lambda p: -len(p.parts))]
        self._save()

    def step(self) -> None:
        """Note what the files look like now, so a later edit can be told from setup's own writes."""
        for rel, entry in self.files.items():
            entry["after"] = _digest(self.root / rel)
        self._save()

    def close(self, state: str) -> None:
        self.step()
        self.state = state
        for rel in [r for r, e in self.files.items() if e["before"] == e["after"]]:
            del self.files[rel]
            (self.folder / "backup" / rel).unlink(missing_ok=True)
        self._save()
        for old in _ids(self.root)[KEEP:]:
            shutil.rmtree(self.root / FOLDER / old, ignore_errors=True)

    def _save(self) -> None:
        data = {"id": self.id, "state": self.state, "files": self.files, "new_folders": self.new_folders,
                "undo": sorted(_undo_ids(self.root) - self.undo_before)}
        tmp = self.folder / "manifest.tmp"
        tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, self.folder / "manifest.json")


@contextlib.contextmanager
def recording(root: Path) -> Iterator[Transaction]:
    """Run setup inside a transaction. An error or Ctrl-C leaves it stopped, ready to recover."""
    tx = Transaction(root)
    try:
        tx.open()
    except BaseException:
        shutil.rmtree(tx.folder, ignore_errors=True)  # setup has not written anything yet
        raise
    try:
        yield tx
    except BaseException:
        tx.close(STOPPED)
        raise
    tx.close(DONE)


# --- status and recover --------------------------------------------------------------------------

def _ids(root: Path) -> List[str]:
    """Newest first."""
    base = root / FOLDER
    return sorted((p.name for p in base.iterdir() if (p / "manifest.json").is_file()), reverse=True) if base.is_dir() else []


def _manifest(root: Path, tid: str) -> Dict[str, Any]:
    if tid not in _ids(root):
        raise SetupTransactionError(f"no setup transaction '{tid}'; list them with: agtoosa setup transaction status")
    try:
        data = json.loads((root / FOLDER / tid / "manifest.json").read_text(encoding="utf-8"))
        names = [*data["files"], *data["new_folders"], *data["undo"]]
        entries = [entry["before"] for entry in data["files"].values()]
        assert len(entries) == len(data["files"]) and isinstance(data["state"], str)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, AssertionError) as exc:
        raise SetupTransactionError(f"the record of setup transaction '{tid}' is damaged") from exc
    if any(PurePosixPath(n).is_absolute() or ".." in PurePosixPath(n).parts or "\\" in n or ":" in n for n in names):
        raise SetupTransactionError(f"setup transaction '{tid}' names a path outside the project")
    return data


def _changed(root: Path, data: Dict[str, Any]) -> List[str]:
    """Files that differ from before the run. A finished run lists only those already."""
    if data["state"] != UNFINISHED:
        return sorted(data["files"])
    return sorted(rel for rel, entry in data["files"].items() if _digest(root / rel) != entry["before"])


def transactions(root: Path) -> List[Dict[str, Any]]:
    """Every recorded setup run, newest first."""
    rows = []
    for tid in _ids(root):
        try:
            data = _manifest(root, tid)
        except SetupTransactionError:
            rows.append({"id": tid, "state": "damaged", "files": []})
            continue
        rows.append({"id": tid, "state": data["state"], "files": _changed(root, data)})
    return rows


def recover(root: Path, tid: str, force: bool = False) -> Dict[str, Any]:
    """Put back every file as it was before that setup run, then drop its record."""
    root = Path(root).resolve()
    data = _manifest(root, tid)
    backup = root / FOLDER / tid / "backup"
    todo, edited, missing = [], [], []
    for rel, entry in data["files"].items():
        now = _digest(root / rel)
        if now == entry["before"]:
            continue
        todo.append(rel)
        if "after" not in entry or now != entry["after"]:
            edited.append(rel)
        if entry["before"] is not None and _digest(backup / rel) != entry["before"]:
            missing.append(rel)
    if missing:
        raise SetupTransactionError(f"the backup of {', '.join(missing)} is missing or damaged; nothing was changed")
    if edited and not force:
        why = ("setup was cut off while it wrote, so these may hold your edits: " if data["state"] == UNFINISHED
               else "these files were edited since that setup run: ")
        raise SetupTransactionError(f"{why}{', '.join(edited)}. Nothing was changed. "
                                    f"To restore them anyway: agtoosa setup transaction recover {tid} --force")
    for rel in todo:
        path = root / rel
        if data["files"][rel]["before"] is None:
            path.unlink()
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(backup / rel, path)
        shutil.copymode(backup / rel, path)
    for uid in data["undo"]:
        shutil.rmtree(root / safe_write.UNDO_DIR / uid, ignore_errors=True)  # they undo writes that are gone now
    shutil.rmtree(root / FOLDER / tid)
    for folder in [*data["new_folders"], FOLDER.as_posix(), safe_write.UNDO_DIR.as_posix(), ".agtoosa"]:
        with contextlib.suppress(OSError):
            (root / folder).rmdir()  # only when it is empty
    return {"id": tid, "restored": sorted(todo)}
