"""Whether the knowledge graph still describes the code on disk."""

import hashlib
import json
from pathlib import Path
from typing import List, Optional

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.scanner import scan_workspace

CODE_SUFFIXES = {
    ".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".rb", ".php",
    ".cs", ".c", ".h", ".cpp", ".hpp", ".swift", ".sh", ".bash", ".prisma",
}


def stale_reason(store: GraphStore, root: Path) -> Optional[str]:
    """Why the graph cannot be trusted for a verdict, or None when it matches the code."""
    recorded = store.get_fingerprints()
    on_disk: List[Path] = [p for p in scan_workspace(root) if p.suffix.lower() in CODE_SUFFIXES]
    if not recorded:
        if on_disk and not store.get_stats().total_nodes:
            return "No knowledge graph has been built for this workspace."
        return None

    signature = store.get_metadata("parser_signature")
    if signature and signature != ParserEngine().parser_signature(root):
        return "The knowledge graph was built by a different parser version or configuration."

    # Files a parser rejected have no fingerprint; they are reported as parse failures instead.
    failed = set(json.loads(store.get_metadata("parse_failures") or "[]"))
    changed = []
    current = set()
    for path in on_disk:
        rel = str(path.relative_to(root))
        current.add(rel)
        if rel in failed:
            continue
        try:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError:
            continue
        if recorded.get(rel) != digest:
            changed.append(rel)
    changed += [p for p in recorded if Path(p).suffix.lower() in CODE_SUFFIXES and p not in current]
    if not changed:
        return None
    shown = ", ".join(sorted(changed)[:5]) + (f" and {len(changed) - 5} more" if len(changed) > 5 else "")
    return f"The knowledge graph is out of date for {len(changed)} code file(s): {shown}."
