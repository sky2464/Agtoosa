"""Direct proofs for migration, derived cache, URL validation, answer surface and watcher (DEV-272)."""

import sqlite3

import pytest

from agtoosa.core.model import Node, NodeType
from agtoosa.graph import migration
from agtoosa.graph.store import GraphStore
from agtoosa.parser.multimodal import derived, url_fetch
from agtoosa.parser.multimodal.derived import DerivedCache, Provenance
from agtoosa.parser.multimodal.url_fetch import FetchOutcome
from agtoosa.semantic.gateway import EgressPermissionError, SemanticProviderConfig
from agtoosa.watcher.watcher import WorkspaceWatcher
from agtoosa.workflow import answer_surface


def test_migration_backup_export_import(tmp_path):
    old_db = tmp_path / "old.db"
    store = GraphStore(old_db)
    store.set_metadata("user.name", "kept")
    store.set_metadata("other", "dropped")
    store.insert_batch([Node("func:a.py:alpha", "alpha", NodeType.FUNCTION, "a.py", 1, 2)], [])
    backup = migration.backup_database(old_db)
    assert backup.exists() and backup != old_db
    assert sqlite3.connect(backup).execute("select count(*) from nodes").fetchone()[0] == 1
    exported = migration.export_manual(store)
    assert exported["metadata"] == {"user.name": "kept"}
    new_store = GraphStore(tmp_path / "new.db")
    counts = migration.import_manual(new_store, exported)
    assert counts["metadata"] == 1
    assert new_store.get_metadata("user.name") == "kept"


def test_derived_provenance_cache_and_egress(tmp_path):
    prov = Provenance("ocr")
    assert prov.as_dict()["adapter"] == "ocr"
    assert prov.label() == "ocr/local/default/p1"
    derived.check_egress(prov, None)
    cloud = Provenance("ocr", provider="anthropic")
    with pytest.raises(EgressPermissionError):
        derived.check_egress(cloud, None)
    derived.check_egress(cloud, SemanticProviderConfig(provider_name="anthropic", allow_cloud_egress=True))
    cache = DerivedCache(tmp_path / "cache")
    assert cache.fetch_derived("k") is None
    cache.store_derived("k", {"text": "hi"})
    assert cache.fetch_derived("k") == {"text": "hi"}


def test_url_validation_and_fetch_outcome():
    assert url_fetch.validate_url("https://example.org/a") is None
    assert "scheme" in url_fetch.validate_url("ftp://example.org/a")
    assert "credentials" in url_fetch.validate_url("https://u:p@example.org/")
    assert "no host" in url_fetch.validate_url("https:///x")
    assert "local" in url_fetch.validate_url("http://localhost/")
    assert "private" in url_fetch.validate_url("http://10.0.0.1/")
    done = FetchOutcome("u", url_fetch.FETCHED)
    assert done.complete is True
    assert FetchOutcome("u", url_fetch.FETCHED, truncated=True).complete is False


def test_answer_surface_contract(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    answer = answer_surface.run_investigation(store, "where is nothing defined here?")
    fields = answer_surface.surface_fields(answer)
    assert set(fields) == set(answer_surface.SURFACE_FIELDS)
    assert fields["coverage"]["level"] in ("none", "partial", "complete")
    payload = answer_surface.answer_payload(store, "where is nothing defined here?")
    assert payload["surface"]["freshness"] in ("fresh", "unverified")


def test_workspace_watcher_changes_and_stop(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    watcher = WorkspaceWatcher(tmp_path, store)
    assert "a.py" in watcher._capture_mtime_snapshot()
    assert watcher.check_changes() == []
    (tmp_path / "b.py").write_text("y = 2\n", encoding="utf-8")
    assert watcher.check_changes() == ["b.py"]
    (tmp_path / "b.py").unlink()
    assert watcher.check_changes() == []

    class Ledger:
        def __init__(self):
            self.calls = []

        def refresh_affected(self, changed, snap, regen):
            self.calls.append((changed, snap))

        def save(self):
            self.calls.append("saved")

    ledger = Ledger()
    watcher.attach_output_ledger(ledger, {})
    watcher._callbacks[-1](["a.py"], None)
    assert ledger.calls[-1] == "saved"
    watcher.stop()
    assert watcher._stop_requested is True
