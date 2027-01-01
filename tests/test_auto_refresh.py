"""Read commands bring the graph up to date, starting with the changed-file check (DEV-287)."""

import errno
import hashlib
import json
import re
import os
from pathlib import Path
import subprocess
import sys
import time

import pytest

from agtoosa.cli.main import main
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.review import freshness
from agtoosa.workflow import auto_refresh


def build(root: Path, files: dict) -> GraphStore:
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    store = GraphStore(root / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(root, store)
    return store


def symbols(store: GraphStore) -> set:
    return {(n["name"], n["path"]) for n in store.get_all_nodes()}


def test_no_change_reports_nothing(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    assert auto_refresh.changed_files(tmp_path, store) == []
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.changed == [] and not result.refreshed


def test_added_file_is_detected_and_indexed(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    assert auto_refresh.changed_files(tmp_path, store) == ["extra.py"]
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed and result.changed == ["extra.py"]
    assert ("added", "extra.py") in symbols(store)
    assert auto_refresh.changed_files(tmp_path, store) == []


def test_edited_file_is_detected_and_reindexed(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "calc.py").write_text("def total():\n    return 2\n\ndef difference():\n    return 0\n", encoding="utf-8")
    assert auto_refresh.changed_files(tmp_path, store) == ["calc.py"]
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed
    assert ("difference", "calc.py") in symbols(store)
    assert auto_refresh.changed_files(tmp_path, store) == []


def test_renamed_file_is_detected_and_moves_its_symbols(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "calc.py").rename(tmp_path / "maths.py")
    assert auto_refresh.changed_files(tmp_path, store) == ["calc.py", "maths.py"]
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed
    assert ("total", "maths.py") in symbols(store)
    assert ("total", "calc.py") not in symbols(store)
    assert auto_refresh.changed_files(tmp_path, store) == []


def test_deleted_file_is_detected_and_removed(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n", "keep.py": "def kept():\n    return 2\n"})
    (tmp_path / "calc.py").unlink()
    assert auto_refresh.changed_files(tmp_path, store) == ["calc.py"]
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed
    assert ("total", "calc.py") not in symbols(store)
    assert ("kept", "keep.py") in symbols(store)
    assert auto_refresh.changed_files(tmp_path, store) == []


def test_unchanged_file_is_not_hashed_when_stat_matches(tmp_path, monkeypatch):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    seen = []
    original = freshness.file_hash

    def tracked(path):
        seen.append(Path(path).name)
        return original(path)

    monkeypatch.setattr(freshness, "file_hash", tracked)
    assert auto_refresh.changed_files(tmp_path, store) == []
    assert seen == []


def test_no_change_check_skips_binary_sniff_for_indexed_files(tmp_path, monkeypatch):
    from agtoosa.parser import scanner

    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    sniffed = []
    monkeypatch.setattr(scanner, "_looks_binary", lambda path: sniffed.append(Path(path).name) or False)
    assert auto_refresh.changed_files(tmp_path, store) == []
    assert sniffed == []
    (tmp_path / "new.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    assert auto_refresh.changed_files(tmp_path, store) == ["new.py"]
    assert sniffed == ["new.py"]


def test_same_length_edit_is_detected_when_mtime_changes(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    path = tmp_path / "calc.py"
    path.write_text("def total():\n    return 2\n", encoding="utf-8")
    assert auto_refresh.changed_files(tmp_path, store) == ["calc.py"]


@pytest.mark.parametrize("first,second", [(b"\n", b"\r\n"), (b"\r\n", b"\n")], ids=["lf-to-crlf", "crlf-to-lf"])
def test_fingerprint_tracks_only_line_ending_change(tmp_path, first, second):
    # DEV-351 AC-2
    path = tmp_path / "calc.py"
    lines = ["# café".encode("utf-8"), b"def total():", b"    return 1", b""]
    path.write_bytes(first.join(lines))
    store = build(tmp_path, {})
    for ending in (first, second):
        if ending == second:
            path.write_bytes(second.join(lines))
            assert auto_refresh.changed_files(tmp_path, store) == ["calc.py"]
            assert auto_refresh.refresh_graph(tmp_path, store).refreshed
        expected = ending.join(lines)
        digest, _, size = store.get_fingerprint_records()["calc.py"]
        assert path.read_bytes() == expected
        assert size == len(expected)
        assert digest == hashlib.sha256(expected).hexdigest()
        assert auto_refresh.changed_files(tmp_path, store, use_stat=False) == []


def test_fingerprint_record_carries_size_and_old_records_still_work(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    content_hash, mtime, size = store.get_fingerprint_records()["calc.py"]
    assert content_hash and mtime and size == (tmp_path / "calc.py").stat().st_size
    # A fingerprint written by an older caller (no size) still compares by hash.
    store.set_fingerprint("calc.py", content_hash, mtime)
    assert auto_refresh.changed_files(tmp_path, store) == []


@pytest.mark.parametrize("changed", ["edit", "delete"])
def test_stale_reason_uses_the_shared_check(tmp_path, changed):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    assert freshness.stale_reason(store, tmp_path) is None
    if changed == "edit":
        (tmp_path / "calc.py").write_text("def total():\n    return 2\n", encoding="utf-8")
    else:
        (tmp_path / "calc.py").unlink()
    assert "out of date for 1 code file" in freshness.stale_reason(store, tmp_path)


def test_more_than_200_changed_files_answers_stale_without_refreshing(tmp_path):
    # DEV-287 AC-2
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    before = symbols(store)
    for index in range(201):
        (tmp_path / f"new_{index}.py").write_text(f"def f{index}():\n    return {index}\n", encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.stale and not result.refreshed
    assert result.reason == "too_many_changes"
    assert result.stale_count == 201
    assert "201 stale file" in result.stale_label
    assert symbols(store) == before
    assert not (tmp_path / ".agtoosa" / auto_refresh.LOCK_FILENAME).exists()


def test_200_changed_files_still_refresh(tmp_path, monkeypatch):
    monkeypatch.setattr(auto_refresh, "TIME_LIMIT_SECONDS", 60.0)
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    for index in range(200):
        (tmp_path / f"new_{index}.py").write_text(f"def f{index}():\n    return {index}\n", encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed and not result.stale
    assert result.stale_count == 0 and result.stale_label is None
    assert auto_refresh.changed_files(tmp_path, store) == []


def test_slow_refresh_times_out_and_keeps_the_previous_snapshot(tmp_path, monkeypatch):
    # DEV-287 AC-2
    from agtoosa.parser.python_parser import PythonASTParser

    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    before = symbols(store)
    (tmp_path / "calc.py").write_text("def total():\n    return 1\n\ndef added():\n    return 2\n", encoding="utf-8")
    monkeypatch.setattr(auto_refresh, "TIME_LIMIT_SECONDS", 0.15)
    original_parse = PythonASTParser.parse

    def slow_parse(self, *args, **kwargs):
        time.sleep(0.25)
        return original_parse(self, *args, **kwargs)

    monkeypatch.setattr(PythonASTParser, "parse", slow_parse)
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.stale and not result.refreshed
    assert result.reason == "timeout" and result.stale_count == 1
    assert symbols(store) == before
    assert not (tmp_path / ".agtoosa" / auto_refresh.LOCK_FILENAME).exists()


def test_live_lock_answers_stale_without_waiting_past_the_limit(tmp_path, monkeypatch):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "calc.py").write_text("def total():\n    return 2\n", encoding="utf-8")
    lock_path = tmp_path / ".agtoosa" / auto_refresh.LOCK_FILENAME
    lock_path.write_text(json.dumps({
        "pid": os.getpid(),
        "start_time": auto_refresh._process_start_time(os.getpid()),
        "token": "someone-else",
    }), encoding="utf-8")
    monkeypatch.setattr(auto_refresh, "TIME_LIMIT_SECONDS", 0.12)
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.stale and not result.refreshed
    assert result.reason == "locked" and result.stale_count == 1
    assert "1 stale file" in result.stale_label
    assert lock_path.exists()


def test_a_refused_lock_is_tried_again_only_on_windows(tmp_path, monkeypatch):  # DEV-350 AC-1 AC-2
    real, refused = os.link, []

    def link(src, dst):
        if not refused:
            refused.append(dst)
            raise PermissionError(errno.EACCES, "Access is denied")
        return real(src, dst)

    monkeypatch.setattr(auto_refresh.os, "link", link)
    path = tmp_path / "refresh.lock"
    if os.name == "nt":
        assert auto_refresh._acquire_lock(path, time.monotonic() + 5)[0]
    else:
        with pytest.raises(PermissionError):
            auto_refresh._acquire_lock(path, time.monotonic() + 5)
    assert refused


def test_lock_left_by_dead_process_is_reclaimed(tmp_path):
    # DEV-287 AC-5
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    lock_path = tmp_path / ".agtoosa" / auto_refresh.LOCK_FILENAME
    lock_path.write_text(json.dumps({"pid": dead.pid, "start_time": "dead-process", "token": "old"}),
                         encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed and result.lock_reclaimed
    assert ("added", "extra.py") in symbols(store)
    assert not lock_path.exists()


def test_lock_with_reused_pid_is_reclaimed(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    lock_path = tmp_path / ".agtoosa" / auto_refresh.LOCK_FILENAME
    lock_path.write_text(json.dumps({
        "pid": os.getpid(),
        "start_time": "a-process-from-before",
        "token": "old",
    }), encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed and result.lock_reclaimed
    assert ("added", "extra.py") in symbols(store)


def test_two_processes_read_at_once_only_one_refreshes(tmp_path):
    # DEV-287 AC-5
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    script = """
import json, sys, time
from pathlib import Path
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.workflow import auto_refresh

root = Path(sys.argv[1])
original = ParserEngine.index_workspace

def slow(self, *args, **kwargs):
    time.sleep(0.35)
    return original(self, *args, **kwargs)

ParserEngine.index_workspace = slow
store = GraphStore(root / ".agtoosa" / "graph.db")
result = auto_refresh.refresh_graph(root, store)
print(json.dumps({"refreshed": result.refreshed, "stale": result.stale, "reason": result.reason}))
"""
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}
    processes = [subprocess.Popen([sys.executable, "-c", script, str(tmp_path)], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, text=True, env=env) for _ in range(2)]
    outputs = []
    for proc in processes:
        stdout, stderr = proc.communicate(timeout=30)
        assert proc.returncode == 0, stderr
        outputs.append(json.loads(stdout.strip().splitlines()[-1]))
    assert sum(1 for out in outputs if out["refreshed"]) == 1
    assert not any(out["stale"] for out in outputs)
    assert ("added", "extra.py") in symbols(store)
    assert auto_refresh.changed_files(tmp_path, store) == []
    assert not (tmp_path / ".agtoosa" / auto_refresh.LOCK_FILENAME).exists()


def test_refresh_logs_counts_without_source_text(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "calc.py").write_text("def total():\n    return 1\n\ndef private_name():\n    return 2\n",
                                      encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed
    log_text = (tmp_path / ".agtoosa" / auto_refresh.LOG_FILENAME).read_text(encoding="utf-8")
    entry = json.loads(log_text.strip().splitlines()[-1])
    assert entry["outcome"] == "refreshed"
    assert entry["changed_file_count"] == 1 and entry["failed_file_count"] == 0
    assert "calc.py" not in log_text and "private_name" not in log_text


def test_failed_parse_keeps_previous_data_and_names_the_file(tmp_path):
    # DEV-287 AC-3
    store = build(tmp_path, {"calc.py": "def old_fn():\n    return 1\n"})
    before = symbols(store)
    (tmp_path / "calc.py").write_text("def broken(:\n", encoding="utf-8")
    (tmp_path / "extra.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed
    assert result.failed == ["calc.py"]
    assert "calc.py" in result.failure_label
    assert ("old_fn", "calc.py") in symbols(store)
    assert ("old_fn", "calc.py") in before and ("broken", "calc.py") not in symbols(store)
    assert ("added", "extra.py") in symbols(store)
    log_text = (tmp_path / ".agtoosa" / auto_refresh.LOG_FILENAME).read_text(encoding="utf-8")
    assert json.loads(log_text.strip().splitlines()[-1])["failed_file_count"] == 1
    # Once the file parses again the new symbol appears and the failure clears.
    (tmp_path / "calc.py").write_text("def fixed():\n    return 3\n", encoding="utf-8")
    result = auto_refresh.refresh_graph(tmp_path, store)
    assert result.refreshed and result.failed == [] and result.failure_label is None
    assert ("fixed", "calc.py") in symbols(store) and ("old_fn", "calc.py") not in symbols(store)


def test_cli_query_and_impact_see_added_and_edited_symbols_without_a_build(tmp_path, capsys):
    # DEV-287 AC-1
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "calc.py").write_text("def total():\n    return 1\n\ndef zeta():\n    return 2\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "query", "zeta"]) == 0
    assert "zeta" in capsys.readouterr().out
    assert ("zeta", "calc.py") in symbols(store)
    (tmp_path / "extra.py").write_text("def omega():\n    return 3\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "graph", "impact", "omega"]) == 0
    assert "omega" in capsys.readouterr().out
    assert ("omega", "extra.py") in symbols(store)


def test_cli_no_refresh_skips_the_check(tmp_path, capsys):
    # DEV-287 AC-6
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def zeta():\n    return 2\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "query", "zeta", "--no-refresh"]) == 0
    assert "extra.py" not in capsys.readouterr().out
    assert ("zeta", "extra.py") not in symbols(store)
    assert main(["-C", str(tmp_path), "query", "zeta"]) == 0
    out = capsys.readouterr().out
    assert "zeta" in out and "extra.py" in out


def test_cli_context_compile_and_next_refresh(tmp_path, capsys):
    # DEV-287 AC-1
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def zebra():\n    return 2\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "context", "compile", "zebra"]) == 0
    assert "zebra" in capsys.readouterr().out
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-901-demo.md").write_text(
        "# DEV-901: Demo\n\n> **Status:** Build-ready\n\n## Acceptance Criteria\n\n- **AC-1**: works.\n\n## Tasks\n\n- [ ] **Task 1.1**: step\n",
        encoding="utf-8")
    (tmp_path / "next_extra.py").write_text("def yak():\n    return 3\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "next"]) == 0
    assert ("yak", "next_extra.py") in symbols(store)
    assert "dry run" not in capsys.readouterr().out
    (tmp_path / "last.py").write_text("def quail():\n    return 4\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "next", "--no-refresh"]) == 0
    assert ("quail", "last.py") not in symbols(store)


def test_cli_without_graph_names_the_one_command_to_create_it(tmp_path, capsys):
    # DEV-287 AC-6
    (tmp_path / "a.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "query", "a"]) == 1
    assert "agtoosa graph build" in capsys.readouterr().out
    assert main(["-C", str(tmp_path), "graph", "impact", "a"]) == 1
    assert "agtoosa graph build" in capsys.readouterr().out
    assert main(["-C", str(tmp_path), "context", "compile", "a"]) == 1
    assert "agtoosa graph build" in capsys.readouterr().out


def test_cli_query_prints_stale_count_when_over_the_file_cap(tmp_path, capsys, monkeypatch):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def zeta():\n    return 2\n", encoding="utf-8")
    monkeypatch.setattr(auto_refresh, "MAX_CHANGED_FILES", 0)
    assert main(["-C", str(tmp_path), "query", "total"]) == 0
    out = capsys.readouterr().out
    assert "1 stale file" in out and "total" in out
    assert ("zeta", "extra.py") not in symbols(store)


def test_read_only_and_scan_graphs_never_refresh(tmp_path):
    # DEV-287 AC-6
    from agtoosa.parser import ParserEngine as Engine

    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def zeta():\n    return 2\n", encoding="utf-8")
    result = auto_refresh.refresh_for_read(tmp_path, store, read_only=True)
    assert not result.refreshed and ("zeta", "extra.py") not in symbols(store)
    # A scan graph sits beside its meta.json in the scan directory.
    scan_dir = tmp_path.parent / (tmp_path.name + "-scan")
    scan_dir.mkdir()
    scan_store = GraphStore(scan_dir / "graph.db")
    Engine().index_workspace(tmp_path, scan_store)
    (scan_dir / "meta.json").write_text("{}", encoding="utf-8")
    before = symbols(scan_store)
    (tmp_path / "later.py").write_text("def quail():\n    return 3\n", encoding="utf-8")
    result = auto_refresh.refresh_for_read(tmp_path, scan_store)
    assert not result.refreshed and symbols(scan_store) == before


def test_mcp_read_tools_see_changed_symbol_without_a_build(tmp_path):
    # DEV-287 AC-1
    from agtoosa.mcp.server import MCPServer

    build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    server = MCPServer(tmp_path)
    (tmp_path / "calc.py").write_text("def total():\n    return 1\n\ndef omega():\n    return 2\n", encoding="utf-8")
    results = json.loads(server.handle_tool_call("agtoosa_search_graph", {"query": "omega"}))
    assert any(r["name"] == "omega" for r in results)
    symbol = json.loads(server.handle_tool_call("agtoosa_get_symbol", {"symbol": "omega"}))
    assert symbol.get("node", {}).get("name") == "omega"
    impact = json.loads(server.handle_tool_call("agtoosa_query_impact", {"target": "omega"}))
    assert impact.get("target", {}).get("name") == "omega"


def test_mcp_scan_graph_never_refreshes(tmp_path):
    from agtoosa.mcp.server import MCPServer

    source = tmp_path / "source"
    source.mkdir()
    (source / "a.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
    scan_dir = tmp_path / "scan"
    scan_dir.mkdir()
    scan_store = GraphStore(scan_dir / "graph.db")
    ParserEngine().index_workspace(source, scan_store)
    (scan_dir / "meta.json").write_text("{}", encoding="utf-8")
    server = MCPServer(source, db_path=scan_dir / "graph.db", read_only=True)
    before = server.store.get_fingerprints()
    (source / "b.py").write_text("def beta():\n    return 2\n", encoding="utf-8")
    results = json.loads(server.handle_tool_call("agtoosa_search_graph", {"query": "beta"}))
    assert results == []
    assert server.store.get_fingerprints() == before


def test_mcp_without_a_graph_does_not_build_one(tmp_path):
    from agtoosa.mcp.server import MCPServer

    (tmp_path / "a.py").write_text("def alpha():\n    return 1\n", encoding="utf-8")
    server = MCPServer(tmp_path)
    assert json.loads(server.handle_tool_call("agtoosa_search_graph", {"query": "alpha"})) == []
    assert server.store.get_fingerprints() == {}


def test_no_change_overhead_measurement_is_recorded_under_the_limit():
    # DEV-287 AC-4: timing is measured on this repository by hand; this checks the recorded median.
    docs = Path(__file__).resolve().parents[1] / "docs"
    text = next(docs.rglob("spec-DEV-287-*.md")).read_text(encoding="utf-8")
    recorded = re.search(r"no changed files.*?median ([\d.]+) ms", text)
    assert recorded and float(recorded.group(1)) <= 200


def graph_shape(store: GraphStore) -> tuple:
    nodes = {(n["id"], n["name"], n["path"]) for n in store.get_all_nodes()}
    edges = {(e["source_id"], e["target_id"], e["edge_type"]) for e in store.get_all_edges()}
    return nodes, edges


def test_one_batch_refreshes_once_and_matches_a_clean_build(tmp_path, monkeypatch):
    # DEV-413 AC-1
    monkeypatch.setattr(auto_refresh, "TIME_LIMIT_SECONDS", 60.0)
    work = tmp_path / "work"
    store = build(work, {"calc.py": "def total():\n    return 1\n", "use.py": "from calc import total\n\ndef run():\n    return total()\n",
                         "old.py": "def gone():\n    return 0\n"})
    (work / "calc.py").write_text("def total():\n    return 2\n\ndef extra():\n    return total()\n", encoding="utf-8")
    (work / "old.py").unlink()
    (work / "use.py").rename(work / "caller.py")
    (work / "new.py").write_text("from calc import extra\n\ndef more():\n    return extra()\n", encoding="utf-8")
    runs = []
    original = ParserEngine.index_workspace

    def counted(self, *args, **kwargs):
        runs.append(1)
        return original(self, *args, **kwargs)

    monkeypatch.setattr(ParserEngine, "index_workspace", counted)
    assert auto_refresh.refresh_graph(work, store).fresh and len(runs) == 1
    assert not auto_refresh.refresh_graph(work, store).refreshed and len(runs) == 1
    clean = GraphStore(tmp_path / "clean" / "graph.db")
    original(ParserEngine(), work, clean)
    assert graph_shape(store) == graph_shape(clean)


def test_a_locked_or_late_refresh_is_never_fresh(tmp_path, monkeypatch):
    # DEV-413 AC-2
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    (tmp_path / "extra.py").write_text("def added():\n    return 2\n", encoding="utf-8")
    monkeypatch.setattr(auto_refresh, "_acquire_lock", lambda *a: (None, False))
    locked = auto_refresh.refresh_graph(tmp_path, store)
    assert locked.reason == "locked" and locked.stale and not locked.fresh
    monkeypatch.setattr(auto_refresh, "TIME_LIMIT_SECONDS", -1.0)
    late = auto_refresh.refresh_graph(tmp_path, store)
    assert late.reason == "timeout" and not late.fresh
