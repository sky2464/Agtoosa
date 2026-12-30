"""Whether the knowledge graph still describes the code on disk."""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.scanner import scan_workspace

CODE_SUFFIXES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".rb", ".php",
    ".cs", ".c", ".h", ".cpp", ".hpp", ".swift", ".sh", ".bash", ".prisma",
}


@dataclass(frozen=True)
class StoredFingerprint:
    """The recorded state of one indexed file."""

    content_hash: str
    mtime: Optional[float] = None
    size: Optional[int] = None


@dataclass
class WorkspaceChanges:
    """What a workspace walk found against the graph's stored fingerprints."""

    added: List[str] = field(default_factory=list)
    modified: List[str] = field(default_factory=list)
    deleted: List[str] = field(default_factory=list)
    unreadable: List[str] = field(default_factory=list)
    unchanged: int = 0

    @property
    def changed(self) -> List[str]:
        return sorted(set(self.added) | set(self.modified) | set(self.deleted))

    @property
    def count(self) -> int:
        return len(self.changed)

    @property
    def is_empty(self) -> bool:
        return not (self.added or self.modified or self.deleted)


def file_hash(path: Path) -> Optional[str]:
    """SHA-256 of a file, or None when it cannot be read."""
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def file_matches(path: Path, stored: StoredFingerprint, *, use_stat: bool = True) -> Optional[bool]:
    """True when the file is unchanged, False when it differs, None when it cannot be read.

    With ``use_stat`` a matching size and modified time prove the file unchanged without
    reading it. Full checks pass ``use_stat=False`` to hash every file.
    """
    if use_stat and stored.size is not None and stored.mtime is not None:
        try:
            stat = path.stat()
        except OSError:
            return None
        if stat.st_size == stored.size and stat.st_mtime == stored.mtime:
            return True
    digest = file_hash(path)
    if digest is None:
        return None
    return digest == stored.content_hash


def stored_fingerprints(store: GraphStore) -> Dict[str, StoredFingerprint]:
    return {
        path: StoredFingerprint(content_hash, mtime, size)
        for path, (content_hash, mtime, size) in store.get_fingerprint_records().items()
    }


def workspace_changes(
    store: GraphStore,
    root: Path,
    *,
    use_stat: bool = True,
    code_only: bool = False,
    ignore: Optional[Iterable[str]] = None,
) -> WorkspaceChanges:
    """Compare scanned workspace files with the graph's stored fingerprints."""
    stored = stored_fingerprints(store)
    on_disk: List[Path] = scan_workspace(root, known_files=set(stored))
    if code_only:
        on_disk = [p for p in on_disk if p.suffix.lower() in CODE_SUFFIXES]
    ignored: Set[str] = set(ignore or ())

    changes = WorkspaceChanges()
    current: Set[str] = set()
    for path in on_disk:
        try:
            rel = path.relative_to(root).as_posix()
        except ValueError:
            continue
        current.add(rel)
        if rel in ignored:
            continue
        record = stored.get(rel)
        if record is None:
            changes.added.append(rel)
            continue
        matches = file_matches(path, record, use_stat=use_stat)
        if matches is True:
            changes.unchanged += 1
        elif matches is False:
            changes.modified.append(rel)
        else:
            changes.unreadable.append(rel)

    for rel in stored:
        if rel in current:
            continue
        if code_only and Path(rel).suffix.lower() not in CODE_SUFFIXES:
            continue
        changes.deleted.append(rel)

    changes.added.sort()
    changes.modified.sort()
    changes.deleted.sort()
    changes.unreadable.sort()
    return changes


def stale_reason(store: GraphStore, root: Path) -> Optional[str]:
    """Why the graph cannot be trusted for a verdict, or None when it matches the code."""
    recorded = store.get_fingerprints()
    # Files a parser rejected have no fingerprint; they are reported as parse failures instead.
    failed = set(json.loads(store.get_metadata("parse_failures") or "[]"))
    changes = workspace_changes(store, root, use_stat=False, code_only=True, ignore=failed)
    if not recorded:
        if changes.added and not store.get_stats().total_nodes:
            return "No knowledge graph has been built for this workspace."
        return None

    signature = store.get_metadata("parser_signature")
    if signature and signature != ParserEngine().parser_signature(root):
        return "The knowledge graph was built by a different parser version or configuration."

    changed = changes.changed
    if not changed:
        return None
    shown = ", ".join(sorted(changed)[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
    return f"The knowledge graph is out of date for {len(changed)} code file(s): {shown}."
