"""DEV-066: single-transaction publication, concurrent readers, parser-change invalidation."""

import sqlite3
import threading
from pathlib import Path

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine


def _write_pair(root: Path, tag: str) -> None:
    (root / "a.py").write_text(f"def fn_{tag}():\n    return 1\n", encoding="utf-8")
    (root / "b.py").write_text(f"def other_{tag}():\n    return fn_{tag}()\n", encoding="utf-8")


def _state(db: Path):
    conn = sqlite3.connect(db)
    try:
        return (
            sorted(r[0] for r in conn.execute("SELECT id FROM nodes WHERE node_type='function'")),
            sorted(r[0] for r in conn.execute("SELECT path FROM file_fingerprints")),
        )
    finally:
        conn.close()


# DEV-366 AC-2: resolution failure rolls back the reset and staged writes together.
@pytest.mark.parametrize("clean", [False, True])
def test_failure_after_staging_rolls_back_the_whole_publication(tmp_path, monkeypatch, clean):
    _write_pair(tmp_path, "one")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store)
    before = _state(tmp_path / "g.db")
    old_hash = store.get_fingerprints()

    _write_pair(tmp_path, "two")
    from agtoosa.parser import resolver

    def boom(self, conn=None, **_progress):
        assert _state(tmp_path / "g.db") == before
        raise RuntimeError("injected write failure during resolution")

    monkeypatch.setattr(resolver.SymbolResolver, "resolve_all_symbols", boom)
    with pytest.raises(RuntimeError):
        ParserEngine().index_workspace(tmp_path, store, clean=clean)

    assert _state(tmp_path / "g.db") == before, "no partial publication may be visible"
    assert store.get_fingerprints() == old_hash


# DEV-366 AC-2
@pytest.mark.parametrize("failure", ["cancel", "syntax", "extract"])
def test_failed_clean_preserves_manual_and_derived_data(tmp_path, monkeypatch, failure):
    from agtoosa.core.model import Node, NodeType
    from agtoosa.parser.python_parser import PythonASTParser

    _write_pair(tmp_path, "one")
    store = GraphStore(tmp_path / "g.db")
    engine = ParserEngine()
    engine.index_workspace(tmp_path, store)
    store.insert_batch([Node(id="story:test", name="test", path="s.md", node_type=NodeType.STORY)], [])
    store.save_embeddings({"func:a.py:fn_one": b"data"}, 1)
    before = store.get_fingerprints()
    _write_pair(tmp_path, "two")

    def cancel(step, *_):
        if failure == "cancel" and step == "link":
            raise KeyboardInterrupt

    def broken(*_):
        raise RuntimeError("extraction failed")

    with monkeypatch.context() as patch:
        if failure == "syntax":
            (tmp_path / "a.py").write_text("def invalid(\n")
        elif failure == "extract":
            patch.setattr(PythonASTParser, "parse", broken)
        with pytest.raises(KeyboardInterrupt if failure == "cancel" else RuntimeError):
            engine.index_workspace(tmp_path, store, clean=True, progress=cancel)
    assert store.get_fingerprints() == before
    assert store.get_node("story:test") and store.get_node("func:a.py:fn_one")
    assert store.get_embedding("func:a.py:fn_one") == b"data"

    _write_pair(tmp_path, "two")
    engine.index_workspace(tmp_path, store, clean=True)
    assert store.get_node("story:test") and store.get_node("func:a.py:fn_two")
    assert not store.get_node("func:a.py:fn_one")
    assert store.get_all_embeddings() == {}


def test_concurrent_readers_see_only_complete_snapshots(tmp_path):
    db = tmp_path / "g.db"
    _write_pair(tmp_path, "one")
    store = GraphStore(db)
    ParserEngine().index_workspace(tmp_path, store)

    seen, errors, stop = set(), [], threading.Event()

    def reader():
        while not stop.is_set():
            try:
                funcs, fps = _state(db)
            except sqlite3.Error as exc:  # pragma: no cover - would fail the test below
                errors.append(exc)
                return
            seen.add((tuple(funcs), tuple(fps)))

    threads = [threading.Thread(target=reader) for _ in range(3)]
    for t in threads:
        t.start()
    try:
        for tag in ("two", "three", "four", "five"):
            _write_pair(tmp_path, tag)
            ParserEngine().index_workspace(tmp_path, store)
    finally:
        stop.set()
        for t in threads:
            t.join()

    assert not errors
    for funcs, _fps in seen:
        tags = {f.rsplit("_", 1)[-1] for f in funcs}
        assert len(tags) == 1, f"mixed snapshot observed: {funcs}"
        assert len(funcs) == 2


def test_parser_signature_change_reindexes_unchanged_files(tmp_path, monkeypatch):
    (tmp_path / "a.py").write_text("def fn():\n    return 1\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store)
    parsed = []
    from agtoosa.parser.python_parser import PythonASTParser
    real = PythonASTParser.parse

    def spy(self, path, root):
        parsed.append(path.name)
        return real(self, path, root)

    monkeypatch.setattr(PythonASTParser, "parse", spy)
    ParserEngine().index_workspace(tmp_path, store)
    assert parsed == [], "unchanged bytes and unchanged parsers must not re-parse"

    monkeypatch.setattr(ParserEngine, "PARSER_VERSION", ParserEngine.PARSER_VERSION + 1)
    ParserEngine().index_workspace(tmp_path, store)
    assert parsed == ["a.py"], "a parser version change must invalidate fingerprints"


def test_deleted_file_is_removed_even_when_signature_changes(tmp_path, monkeypatch):
    _write_pair(tmp_path, "one")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store)
    (tmp_path / "b.py").unlink()
    monkeypatch.setattr(ParserEngine, "PARSER_VERSION", ParserEngine.PARSER_VERSION + 1)
    ParserEngine().index_workspace(tmp_path, store)
    assert "b.py" not in store.get_fingerprints()
    assert store.get_node("func:b.py:other_one") is None
