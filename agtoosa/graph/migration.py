"""Backed-up migration that keeps manual records and user configuration (DEV-274 AC-5).

`migrate_preserving_manual` copies the old database to a timestamped backup first, then
carries manual lifecycle/evidence records and `user.`/`config.` metadata into a fresh
database. If the backup cannot be made the migration stops before touching anything.
"""

from __future__ import annotations

import sqlite3
import time
from pathlib import Path
from typing import Any, Dict

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.store import GraphStore

MANUAL_EDGE_TYPES = ("implements", "verifies", "evidenced_by")
CONFIG_PREFIXES = ("user.", "config.")


def backup_database(db_path: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    dest = db_path.with_name(f"{db_path.name}.bak-{stamp}")
    n = 1
    while dest.exists():
        dest = db_path.with_name(f"{db_path.name}.bak-{stamp}-{n}")
        n += 1
    src = sqlite3.connect(db_path)
    try:
        dst = sqlite3.connect(dest)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    return dest


def export_manual(store: GraphStore) -> Dict[str, Any]:
    nodes = [n for t in GraphStore.MANUAL_RECORD_NODE_TYPES for n in store.get_nodes_by_type(t)]
    keep = {n["id"] for n in nodes}
    edges = [e for e in store.get_all_edges() if e["edge_type"] in MANUAL_EDGE_TYPES and e["source_id"] in keep]
    meta = {}
    with store._get_connection() as conn:
        for row in conn.execute("SELECT key, value FROM metadata;"):
            if row["key"].startswith(CONFIG_PREFIXES):
                meta[row["key"]] = row["value"]
    return {"nodes": nodes, "edges": edges, "metadata": meta}


def import_manual(store: GraphStore, data: Dict[str, Any]) -> Dict[str, int]:
    nodes = [Node(id=n["id"], name=n["name"], node_type=NodeType(n["node_type"]), path=n["path"],
                  start_line=n.get("start_line"), end_line=n.get("end_line"),
                  docstring=n.get("docstring"), metadata=n.get("metadata") or {}) for n in data["nodes"]]
    edges = [Edge(source_id=e["source_id"], target_id=e["target_id"], edge_type=EdgeType(e["edge_type"]),
                  provenance=e.get("provenance") or "manual", metadata=e.get("metadata") or {}) for e in data["edges"]]
    store.insert_batch(nodes, edges)
    for k, v in data["metadata"].items():
        store.set_metadata(k, v)
    return {"nodes": len(nodes), "edges": len(edges), "metadata": len(data["metadata"])}


def migrate_preserving_manual(old_db: Path, new_db: Path) -> Dict[str, Any]:
    """Back up `old_db`, then seed `new_db` with its manual records and configuration."""
    if new_db.resolve() == old_db.resolve():
        raise ValueError("the new database must be a different file from the old one")
    backup = backup_database(old_db)
    carried = import_manual(GraphStore(new_db), export_manual(GraphStore(old_db)))
    return {"backup": str(backup), "carried": carried}
