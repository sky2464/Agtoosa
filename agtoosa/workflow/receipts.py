"""Coverage receipts (DEV-245): requested scope, analyzed set and what was not examined.

Computed from the scanner, the graph's fingerprints and parse warnings, never from the analysis
that produced the findings, so a reviewer cannot grade its own coverage.
"""

import json
import os
from pathlib import Path
from typing import List, Optional, Set

from agtoosa.core.findings import Receipt, Unexamined
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.scanner import (
    DEFAULT_IGNORE_DIRS_LOWER, DEFAULT_IGNORE_EXTENSIONS, DEFAULT_IGNORE_FILENAMES, MAX_FILE_BYTES, scan_workspace,
)

PARSE_FAILURE, NOT_INDEXED, UNSUPPORTED, SIZE_LIMIT = "parse_failure", "not_indexed", "unsupported_language", "size_limit"


def _parse_failures(store: GraphStore) -> Set[str]:
    failed: Set[str] = set()
    try:
        failed |= set(json.loads(store.get_metadata("parse_failures") or "[]"))
    except ValueError:
        pass
    for node in store.get_nodes_by_type("file"):
        if (node.get("metadata") or {}).get("parse_warning"):
            failed.add(node["path"])
    return failed


def _oversized(root: Path) -> List[str]:
    found = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d.lower() not in DEFAULT_IGNORE_DIRS_LOWER]
        for name in filenames:
            path = Path(dirpath) / name
            if path.suffix.lower() in DEFAULT_IGNORE_EXTENSIONS or name.lower() in DEFAULT_IGNORE_FILENAMES:
                continue
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    found.append(path.relative_to(root).as_posix())
            except OSError:
                continue
    return found


def build_receipt(store: GraphStore, root: Path, scope: Optional[List[str]] = None,
                  require_all: bool = False) -> Receipt:
    """Receipt for the whole workspace, or for ``scope`` (for example the files a review covers).

    Parse failures and files missing from the graph are *required* (they make the run incomplete).
    Unsupported languages and size-limit skips are listed, and required only with ``require_all``.
    """
    scanned = {p.relative_to(root).as_posix() for p in scan_workspace(root)}
    oversized = set(_oversized(root))
    wanted = set(scope) if scope is not None else scanned | oversized
    wanted = {w for w in wanted if (root / w).is_file()}
    fingerprints = set(store.get_fingerprints())
    failed = _parse_failures(store)
    parsers = ParserEngine().parsers

    unexamined: List[Unexamined] = []
    analyzed = 0
    for rel in sorted(wanted):
        if rel in oversized:
            unexamined.append(Unexamined(rel, SIZE_LIMIT, require_all))
        elif rel not in scanned:
            continue  # excluded by the scanner on purpose (ignored dir, binary, secret file): not in scope
        elif rel in failed:
            unexamined.append(Unexamined(rel, PARSE_FAILURE, True))
        elif rel not in fingerprints:
            unexamined.append(Unexamined(rel, NOT_INDEXED, True))
        elif not any(p.can_parse(Path(rel)) for p in parsers):
            unexamined.append(Unexamined(rel, UNSUPPORTED, require_all))
        else:
            analyzed += 1
    requested = analyzed + len(unexamined)
    return Receipt(requested=requested, analyzed=analyzed, unexamined=unexamined)
