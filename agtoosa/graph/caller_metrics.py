"""Caller evidence for editor symbol metrics."""

import sqlite3
from collections.abc import Iterable

from agtoosa.graph.store import GraphStore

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
    return caller_names_batch(conn, [symbol_id])[symbol_id]


def caller_names_batch(conn: sqlite3.Connection, symbol_ids: Iterable[str]) -> dict[str, list[str]]:
    """Include empty lists for symbols without incoming calls."""
    return GraphStore.caller_names_by_id(conn, symbol_ids)
