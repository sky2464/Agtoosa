"""Citations for context packs (DEV-255): where an item came from, why it is there, is it stale.

A citation carries file, line range, revision (the graph's content hash of that file when it was
indexed) and an inclusion reason. Freshness compares the file on disk with that revision, so an
edit made after the last graph build is flagged without a rebuild.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, Optional

FRESH, STALE, MISSING, UNINDEXED = "fresh", "stale", "missing", "unindexed"


@dataclass(frozen=True)
class Citation:
    path: str
    start_line: Optional[int]
    end_line: Optional[int]
    revision: str
    reason: str
    freshness: str
    score: Optional[float] = None

    @property
    def location(self) -> str:
        if not self.start_line:
            return self.path
        end = self.end_line if self.end_line and self.end_line != self.start_line else None
        return f"{self.path}:L{self.start_line}" + (f"-L{end}" if end else "")

    def render(self) -> str:
        flag = "" if self.freshness == FRESH else f" ⚠️ {self.freshness}"
        return f"[src: {self.location} @{self.revision or 'none'}{flag} | why: {self.reason}]"

    def to_dict(self) -> Dict[str, Any]:
        return {"path": self.path, "start_line": self.start_line, "end_line": self.end_line,
                "revision": self.revision, "reason": self.reason, "freshness": self.freshness, "score": self.score}


def workspace_root_for(db_path: Path) -> Path:
    """Default graph location is <root>/.agtoosa/graph.db."""
    return Path(db_path).resolve().parent.parent


def freshness_of(root: Path, rel_path: str, fps: Dict[str, str]) -> str:
    recorded = fps.get(rel_path)
    if recorded is None:
        return UNINDEXED
    try:
        current = hashlib.sha256((root / rel_path).read_bytes()).hexdigest()
    except OSError:
        return MISSING
    return FRESH if current == recorded else STALE


def cite(root: Path, node: Dict[str, Any], reason: str, fps: Dict[str, str], score: Optional[float] = None) -> Citation:
    path = str(node.get("path") or "")
    return Citation(
        path=path,
        start_line=node.get("start_line"),
        end_line=node.get("end_line"),
        revision=(fps.get(path) or "")[:12],
        reason=reason,
        freshness=freshness_of(root, path, fps),
        score=score,
    )


def resolves(root: Path, citation: Citation) -> bool:
    """True when the cited file exists and the cited start line is inside it."""
    target = root / citation.path
    if not target.is_file():
        return False
    if not citation.start_line:
        return True
    try:
        with target.open("rb") as fh:
            lines = sum(1 for _ in fh)
    except OSError:
        return False
    return 1 <= citation.start_line <= max(lines, 1)
