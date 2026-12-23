"""Bring the knowledge graph up to date before a read command answers (DEV-287)."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.review.freshness import workspace_changes


@dataclass
class RefreshResult:
    """What a changed-file check and the refresh it triggered did."""

    changed: List[str] = field(default_factory=list)
    refreshed: bool = False
    failed: List[str] = field(default_factory=list)
    duration_ms: float = 0.0


def changed_files(workspace_root: Path, store: GraphStore, *, use_stat: bool = True) -> List[str]:
    """Paths added, modified or deleted since the stored fingerprints."""
    return workspace_changes(store, workspace_root, use_stat=use_stat).changed


def refresh_graph(workspace_root: Path, store: GraphStore,
                  engine: Optional[ParserEngine] = None) -> RefreshResult:
    """Refresh the graph when files changed and report what happened."""
    started = time.monotonic()
    changes = workspace_changes(store, workspace_root, use_stat=True)
    result = RefreshResult(changed=changes.changed)
    if changes.changed:
        engine = engine or ParserEngine()
        engine.index_workspace(workspace_root, store, clean=False)
        result.refreshed = True
    try:
        result.failed = json.loads(store.get_metadata("parse_failures") or "[]")
    except (TypeError, ValueError):
        result.failed = []
    result.duration_ms = round((time.monotonic() - started) * 1000, 2)
    return result
