"""Caller evidence for editor symbol metrics."""

import sqlite3

from agtoosa.core.model import EdgeType


def caller_names(conn: sqlite3.Connection, symbol_id: str) -> list[str]:
    """Return one name per distinct incoming caller, even for namesakes."""
    rows = conn.execute(
        """
        SELECT DISTINCT n.id, n.name
        FROM edges e JOIN nodes n ON n.id = e.source_id
        WHERE e.target_id = ? AND e.edge_type = ?
        ORDER BY n.name, n.id
        """,
        (symbol_id, EdgeType.CALLS.value),
    )
    return [row[1] for row in rows]
