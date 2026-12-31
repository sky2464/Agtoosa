"""Caller evidence for editor symbol metrics."""

import sqlite3

from agtoosa.core.model import EdgeType

__benchmark_args__ = {"caller_risk": (5,)}


def caller_risk(count: int) -> str:
    """Classify a symbol by the number of distinct callers."""
    if count >= 10:
        return "CRITICAL"
    if count >= 5:
        return "HIGH"
    if count >= 1:
        return "MODERATE"
    return "LOW"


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
