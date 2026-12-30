"""The official packs, read from the data files in ``packs/`` (DEV-234, DEV-333). Plain Markdown; no code is installed.

Each folder holds one pack: a ``manifest.json`` and the files it lists. ``PACKS`` is read on first use, so a
damaged pack stops only the commands that need it, and ``registry validate`` can still report what is wrong.
"""

import functools
import json
import re
from pathlib import Path
from typing import Any, Dict, List

PACKS_DIR = Path(__file__).resolve().parent / "packs"
MANIFEST = "manifest.json"
MAX_FILE_BYTES = 256 * 1024
NAME = re.compile(r"[a-z][a-z0-9-]{1,40}")


class PackError(ValueError):
    pass


def escapes(rel: Any) -> bool:
    """True for anything but a plain relative path that stays inside its folder on every platform."""
    return not isinstance(rel, str) or not rel or rel.startswith("/") or "\\" in rel or ":" in rel or ".." in rel.split("/")


def pack_text(folder: Path, rel: str) -> str:
    """The text of one pack file; refuses a path or a symlink that leads out of the pack, and an oversized file."""
    if escapes(rel) or not (folder / rel).resolve().is_relative_to(folder.resolve()):
        raise PackError(f"{rel}: path escapes the pack")
    path = folder / rel
    if not path.is_file():
        raise PackError(f"{rel}: listed but missing")
    if path.stat().st_size > MAX_FILE_BYTES:
        raise PackError(f"{rel}: too large")
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        raise PackError(f"{rel}: not readable as UTF-8 text") from None


def read_manifest(folder: Path) -> Dict[str, Any]:
    try:
        doc = json.loads(pack_text(folder, MANIFEST))
    except json.JSONDecodeError:
        raise PackError(f"{MANIFEST}: not valid JSON") from None
    if not isinstance(doc, dict):
        raise PackError(f"{MANIFEST}: must be a JSON object")
    return doc


def pack_folders(base: Path = PACKS_DIR) -> List[Path]:
    return sorted(p for p in base.iterdir() if p.is_dir())


def read_pack(folder: Path) -> Dict[str, Any]:
    """The installable form of a pack folder: the manifest's identity plus the text of every file it lists."""
    doc = read_manifest(folder)
    try:
        name = doc["name"]
        pack = {"name": name, "version": doc["version"], "kind": doc["kind"], "summary": doc["summary"],
                "files": {f"{name}/{rel}": pack_text(folder, rel) for rel in doc["files"]}}
    except (KeyError, TypeError):
        raise PackError(f"{folder.name}: incomplete {MANIFEST}; run `agtoosa registry validate`") from None
    if name != folder.name or not NAME.fullmatch(name):
        raise PackError(f"{folder.name}: the pack name must match its folder")
    if doc.get("includes"):
        pack["includes"] = doc["includes"]
    return pack


@functools.lru_cache(maxsize=1)
def _official() -> Dict[str, Dict[str, Any]]:
    return {folder.name: read_pack(folder) for folder in pack_folders()}


def __getattr__(attr: str) -> Any:
    if attr == "PACKS":
        return _official()
    raise AttributeError(f"module {__name__!r} has no attribute {attr!r}")
