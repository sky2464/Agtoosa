"""Client-independent graph trust contract."""

import json
import os

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.graph.trust_report import report
from agtoosa.parser import ParserEngine


@pytest.fixture
def graph(tmp_path):
    (tmp_path / "one.py").write_text("def one(): return 1\n")
    store = GraphStore(tmp_path / ".agtoosa/graph.db")
    ParserEngine().index_workspace(tmp_path, store)
    return store


def test_snapshot_and_resolution_evidence(tmp_path, graph):
    # DEV-381 AC-1
    data = report(tmp_path, graph)
    assert json.loads(json.dumps(data)) == data
    assert data["version"] == 1 and data["complete"] and not data["reasons"]
    assert data["coverage"] == {"indexed": 1, "covered": 1, "eligible": 1}
    assert data["freshness"] == {"status": "current", "added": 0, "changed": 0, "deleted": 0}
    with graph._get_connection() as conn:
        conn.executemany(
            "INSERT INTO edges(source_id,target_id,edge_type,provenance) VALUES ('x','y','calls',?)",
            [("unresolved",), ("unresolved",), ("ambiguous",)],
        )
    data = report(tmp_path, graph)
    assert data["provenance"]["unresolved"] == data["unresolved"] == 2
    assert data["provenance"]["ambiguous"] == 1
    assert data["status"] == "partial" and not data["complete"]
    assert "path aliases" in " ".join(data["reasons"])


def test_missing_never_means_zero_unresolved(tmp_path):
    # DEV-381 AC-2
    for store in (None, GraphStore(tmp_path / ".agtoosa/graph.db")):
        data = report(tmp_path, store)
        assert data["status"] == "missing" and not data["complete"]
        assert data["unresolved"] is None and data["freshness"]["status"] == "unknown"
        assert "agtoosa graph build" in data["reasons"][0]


def test_content_not_timestamps_and_file_set_drift(tmp_path, graph):
    # DEV-381 AC-2
    path = tmp_path / "one.py"
    stat = path.stat()
    path.write_text("def one(): return 2\n")
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    data = report(tmp_path, graph)
    assert data["freshness"]["changed"] == 1 and data["coverage"]["covered"] == 0
    assert data["status"] == "stale" and not data["complete"]
    path.rename(tmp_path / "two.py")
    data = report(tmp_path, graph)
    assert data["freshness"] == {"status": "stale", "added": 1, "changed": 0, "deleted": 1}


@pytest.mark.parametrize("key,value,status", [
    ("parse_failures", '["one.py"]', "partial"),
    ("parse_failures", "invalid", "partial"),
    ("parser_signature", "", "partial"),
    ("parser_signature", "different", "stale"),
    ("project_ingest_failures", '["bad record"]', "partial"),
])
def test_failed_or_unverifiable_index(tmp_path, graph, key, value, status):
    # DEV-381 AC-2
    graph.set_metadata(key, value)
    data = report(tmp_path, graph)
    assert data["status"] == status and data["reasons"] and not data["complete"]


def test_partial_scan_and_missing_records(tmp_path, graph, monkeypatch):
    # DEV-381 AC-2
    from agtoosa.graph import trust_report

    scan = trust_report.scan_workspace_report(tmp_path)
    monkeypatch.setattr(trust_report, "scan_workspace_report", lambda root: scan)
    scan.truncated = "max_depth"
    data = report(tmp_path, graph)
    assert not data["complete"] and data["freshness"]["status"] == "unknown"
    scan.truncated = None
    with graph._get_connection() as conn:
        conn.execute("DELETE FROM nodes")
    data = report(tmp_path, graph)
    assert data["status"] == "partial" and data["coverage"]["covered"] == 0
