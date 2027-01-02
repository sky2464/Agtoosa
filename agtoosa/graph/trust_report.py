"""Read-only, local graph evidence shared by all clients (DEV-381)."""

import json
import sqlite3
from pathlib import Path

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.scanner import SKIP_OVERSIZED, SKIP_UNREADABLE, scan_workspace_report
from agtoosa.review.freshness import file_hash


def report(root: Path, store: GraphStore | None) -> dict:
    """Describe one graph snapshot. Complete means checked, not proven correct.

    Coverage counts scan-eligible files with current fingerprints and graph
    records. Unresolved and ambiguous are separate edge provenance categories.
    """
    root = Path(root).resolve()
    reasons = []
    coverage = dict(indexed=0, eligible=0, covered=0)
    freshness = dict(status="unknown", added=0, changed=0, deleted=0)
    result = dict(version=1, status="missing", complete=False, provenance={},
                  coverage=coverage, unresolved=None, freshness=freshness, reasons=reasons)
    try:
        scan = scan_workspace_report(root)
        files = {p.relative_to(root).as_posix(): p for p in scan.files}
        coverage["eligible"] = len(files)
        if store is None or not store.db_path.is_file():
            reasons.append("No graph database. Run agtoosa graph build.")
            return result
        with store.read_snapshot() as conn:
            hashes = dict(conn.execute("SELECT path, content_hash FROM file_fingerprints"))
            paths = {row[0] for row in conn.execute("SELECT DISTINCT path FROM nodes")}
            metadata = dict(conn.execute("SELECT key, value FROM metadata"))
            provenance = dict(conn.execute(
                "SELECT provenance, COUNT(*) FROM edges GROUP BY provenance ORDER BY provenance"
            ))
    except (OSError, sqlite3.Error, ValueError):
        reasons.append("Cannot read workspace or graph. Check permissions and run agtoosa graph build.")
        return result

    coverage["indexed"] = len(hashes)
    result["provenance"] = provenance
    if not hashes:
        reasons.append("No file fingerprints. Run agtoosa graph build in a populated workspace.")
        return result

    result["unresolved"] = provenance.get("unresolved", 0)
    if result["unresolved"]:
        reasons.append(f"{result['unresolved']} references not matched to project code, including library calls. If a link you expect is missing, check imports and path aliases.")
    if provenance.get("ambiguous"):
        reasons.append(f"{provenance['ambiguous']} references could mean more than one thing. Use full names where it matters.")
    if any(not key or key == "unknown" for key in provenance):
        reasons.append("Unknown edge provenance. Verify the graph producer.")

    unknown = bool(scan.truncated or scan.skipped[SKIP_UNREADABLE] or scan.skipped[SKIP_OVERSIZED])
    if unknown:
        reasons.append("Incomplete scan. Check read permissions, file sizes and scan limits.")
    failed = set()
    for key in ("parse_failures", "project_ingest_failures"):
        try:
            failures = json.loads(metadata.get(key, "[]" if key == "project_ingest_failures" else "null"))
            if not isinstance(failures, list):
                raise ValueError
            if key == "parse_failures":
                failed.update(failures)
            if failures:
                reasons.append(f"{key}: {len(failures)}. Correct rejected inputs and rebuild.")
        except (ValueError, TypeError):
            unknown = True
            reasons.append(f"Missing or invalid {key} metadata. Run agtoosa graph build.")

    signature = metadata.get("parser_signature")
    if not signature:
        unknown = True
        reasons.append("Missing parser signature. Run agtoosa graph build.")
    parser_changed = bool(signature and signature != ParserEngine().parser_signature(root))
    if parser_changed:
        reasons.append("Parser or resolution configuration changed. Run agtoosa graph build.")

    freshness["added"] = len(files.keys() - hashes.keys() - failed)
    freshness["deleted"] = len(hashes.keys() - files.keys())
    for name in files.keys() & hashes.keys() - failed:
        digest = file_hash(files[name])
        if digest is None:
            unknown = True
            reasons.append("File unreadable during verification. Check permissions and retry.")
            break
        if digest != hashes[name]:
            freshness["changed"] += 1
        elif name in paths:
            coverage["covered"] += 1
    if hashes.keys() - paths:
        reasons.append("Indexed files lack graph records. Run agtoosa graph build --clean.")
    stale = parser_changed or any(freshness[k] for k in ("added", "changed", "deleted"))
    if stale and not parser_changed:
        reasons.append("Workspace files differ from the index. Run agtoosa graph build.")
    freshness["status"] = "stale" if stale else "unknown" if unknown or failed else "current"
    result["status"] = "stale" if stale else "partial" if reasons else "complete"
    result["complete"] = result["status"] == "complete"
    return result
