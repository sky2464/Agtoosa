"""Safe, undoable file writes for commands that write files (DEV-190).

``write`` refuses content that looks like a credential, journals the previous state of the file under
``.agtoosa/undo/<id>/`` and then writes. ``undo`` restores the file (or removes it when the command
created it), and refuses if the file was edited since unless forced. The journal keeps the newest 50 entries.

Scope: only commands that call ``write`` are covered. It is not a backup of the whole tree and it does not
cover files an agent edits through its own tools.
"""

import datetime
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core.security import redact_secrets

UNDO_DIR = Path(".agtoosa") / "undo"
KEEP = 50
MARK = "agtoosa: allow-secret"


class SafeWriteError(ValueError):
    pass


def find_root(path: Path) -> Path:
    """Nearest folder above ``path`` with ``.git`` or ``.agtoosa``. ``~/.agtoosa`` holds user state,
    so it never makes the home folder a project (DEV-424)."""
    try:
        home = Path.home().resolve()
    except (RuntimeError, OSError):
        home = None
    for parent in [path.parent, *path.parent.parents]:
        if (parent / ".git").exists():
            return parent
        if (parent / ".agtoosa").is_dir() and (home is None or parent.resolve() != home):
            return parent
    return path.parent


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def has_secret(text: str) -> bool:
    lines = [ln for ln in text.split("\n") if MARK not in ln]
    return any(redact_secrets(ln) != ln for ln in lines)


def same_newlines(like: Path, text: str) -> str:
    """``text`` with CRLF line endings when every line of the file ``like`` ends that way (DEV-325)."""
    try:
        data = like.read_bytes()
    except OSError:
        return text
    if not data.count(b"\n") or data.count(b"\r\n") != data.count(b"\n"):
        return text
    return text.replace("\r\n", "\n").replace("\n", "\r\n")


def write(path: Path, text: str, root: Optional[Path] = None, label: str = "write", check_secrets: bool = True,
          journal: bool = True) -> str:
    """Write ``text`` to ``path``; returns the undo id."""
    root = root or find_root(path)
    if check_secrets and has_secret(text):
        raise SafeWriteError(f"refusing to write {path.name}: the content looks like it contains a credential "
                             f"(remove it, or mark a known test value with '{MARK}')")
    if not journal:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text.encode("utf-8"))
        return ""
    base = root / UNDO_DIR
    n = len(list(base.iterdir())) if base.is_dir() else 0
    uid = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%S%f") + f"-{n:04d}"
    entry = base / uid
    existed = path.is_file()
    before = path.read_bytes() if existed else b""
    try:
        rel = path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        raise SafeWriteError(f"{path} is outside the workspace") from None
    entry.mkdir(parents=True)
    if existed:
        (entry / "before").write_bytes(before)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = text.encode("utf-8")
    path.write_bytes(data)
    (entry / "manifest.json").write_text(json.dumps({"id": uid, "path": rel, "existed": existed, "label": label,
                                                    "sha_after": _sha(data)}) + "\n", encoding="utf-8")
    entries = sorted(p for p in base.iterdir() if p.is_dir())
    for old in entries[:-KEEP]:
        shutil.rmtree(old, ignore_errors=True)
    return uid


def entries(root: Path) -> List[Dict[str, Any]]:
    base = root / UNDO_DIR
    out = []
    for p in sorted(base.iterdir(), reverse=True) if base.is_dir() else []:
        try:
            out.append(json.loads((p / "manifest.json").read_text(encoding="utf-8")))
        except (OSError, ValueError):
            continue
    return out


def undo(root: Path, uid: Optional[str] = None, force: bool = False) -> Dict[str, Any]:
    items = entries(root)
    if not items:
        raise SafeWriteError("nothing to undo")
    entry = items[0] if not uid else next((e for e in items if e["id"] == uid), None)
    if entry is None:
        raise SafeWriteError(f"no undo entry '{uid}'")
    target = root / entry["path"]
    if not force:
        newer = [e["id"] for e in items if e["path"] == entry["path"] and e["id"] > entry["id"]]
        if newer:
            raise SafeWriteError(f"{entry['path']} was written again by a later command ({newer[0]}); undo that first or use --force")
        if target.is_file() and _sha(target.read_bytes()) != entry["sha_after"]:
            raise SafeWriteError(f"{entry['path']} was edited after the command wrote it; undo would lose those edits (use --force)")
    folder = root / UNDO_DIR / entry["id"]
    if entry["existed"]:
        target.write_bytes((folder / "before").read_bytes())
    elif target.exists():
        target.unlink()
    shutil.rmtree(folder, ignore_errors=True)
    return {"id": entry["id"], "path": entry["path"], "action": "restored" if entry["existed"] else "removed"}
