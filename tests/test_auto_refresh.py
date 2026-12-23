"""Read commands bring the graph up to date, starting with the changed-file check (DEV-287)."""

from pathlib import Path

import pytest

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


def test_same_length_edit_is_detected_when_mtime_changes(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    path = tmp_path / "calc.py"
    path.write_text("def total():\n    return 2\n", encoding="utf-8")
    assert auto_refresh.changed_files(tmp_path, store) == ["calc.py"]


def test_fingerprint_record_carries_size_and_old_records_still_work(tmp_path):
    store = build(tmp_path, {"calc.py": "def total():\n    return 1\n"})
    content_hash, mtime, size = store.get_fingerprint_records()["calc.py"]
    assert content_hash and mtime and size == len("def total():\n    return 1\n")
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
