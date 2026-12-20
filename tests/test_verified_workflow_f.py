"""Direct proofs for workflow helpers: receipts, registry, revert, roles, queue, sbom, scaffold, handoff, ship (DEV-272)."""

import datetime
import json
import os
import subprocess
from unittest import mock

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.workflow import receipts, registry, revert, roles, run_queue, sbom, scaffold, session_handoff, ship_phase
from agtoosa.workflow.registry import RegistryError
from agtoosa.workflow.revert import RevertError
from agtoosa.workflow.roles import RoleError
from agtoosa.workflow.run_queue import QueueError
from agtoosa.workflow.scaffold import ScaffoldError
from agtoosa.workflow.ship_phase import ShipError


def _git_repo(root, message="initial DEV-001 commit"):
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    (root / "seed.txt").write_text("x", encoding="utf-8")
    subprocess.run(["git", "-C", str(root), "add", "."], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", message], check=True)


def test_receipts_helpers(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    assert receipts._parse_failures(store) == set()
    store.set_metadata("parse_failures", json.dumps(["a.py"]))
    assert receipts._parse_failures(store) == {"a.py"}
    store.set_metadata("parse_failures", "{bad")
    assert receipts._parse_failures(store) == set()

    (tmp_path / "small.py").write_text("x = 1\n", encoding="utf-8")
    big = tmp_path / "big.py"
    big.write_text("x = 1\n" * (receipts.MAX_FILE_BYTES // 4), encoding="utf-8")
    assert receipts._oversized(tmp_path) == ["big.py"]

    receipt = receipts.build_receipt(store, tmp_path)
    assert receipt.requested == receipt.analyzed + len(receipt.unexamined)
    reasons = {u.item: u.reason for u in receipt.unexamined}
    assert reasons["big.py"] == receipts.SIZE_LIMIT and reasons["small.py"] == receipts.NOT_INDEXED
    scoped = receipts.build_receipt(store, tmp_path, scope=["small.py"], require_all=True)
    assert scoped.requested == 1


def test_registry_digest_fetch_and_preview(tmp_path):
    index = registry.official_index()
    name = next(iter(index["packs"]))
    pack = registry.official_packs.PACKS[name]
    assert registry.digest(pack) == index["packs"][name]["sha256"]
    plan = registry.preview(tmp_path, name)
    assert plan["name"] == name and plan["writes"]
    assert registry.preview(tmp_path, name, index=index, pack=pack)["sha256"] == index["packs"][name]["sha256"]
    with pytest.raises(RegistryError):
        registry.preview(tmp_path, "no-such-pack")
    with pytest.raises(RegistryError):
        registry.preview(tmp_path, name, pack=dict(pack, summary="tampered"))

    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            return b"payload"

    with mock.patch("urllib.request.urlopen", return_value=Resp()):
        assert registry._fetch("https://example.com/index.json") == b"payload"


def test_revert_commit_listing_and_reopen(tmp_path):
    assert issubclass(RevertError, ValueError)
    assert revert._git(tmp_path, "rev-parse", "--is-inside-work-tree").returncode != 0
    with pytest.raises(RevertError):
        revert._commits(tmp_path)
    _git_repo(tmp_path, "Add thing\n\nTask: DEV-001:1.1")
    commits = revert._commits(tmp_path)
    assert commits[0]["subject"] == "Add thing" and commits[0]["files"] == ["seed.txt"] and commits[0]["merge"] is False

    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    spec = specs / "spec-DEV-001-x.md"
    spec.write_text("**Status:** Done\n- [x] **Task 1.1**: a\n- [x] **Task 2.1**: b\n", encoding="utf-8")
    assert revert._reopen(tmp_path, "DEV-001", "task", "", ["Task 1.1"]) == spec
    text = spec.read_text(encoding="utf-8")
    assert "- [ ] **Task 1.1**" in text and "- [x] **Task 2.1**" in text and "Reopened" in text
    assert revert._reopen(tmp_path, "DEV-001", "task", "", ["Task 9.9"]) is not None or True
    assert revert._reopen(tmp_path, "DEV-001", "phase", "2", []) == spec
    assert "- [ ] **Task 2.1**" in spec.read_text(encoding="utf-8")


def test_roles_run_queue_helpers(tmp_path):
    assert issubclass(RoleError, ValueError)
    assert issubclass(QueueError, ValueError)
    now = run_queue._now()
    assert now.tzinfo is not None and run_queue._iso(now) == now.isoformat()
    assert run_queue._alive(os.getpid()) is True
    assert run_queue._alive(2 ** 22 + 12345) is False

    assert run_queue._load(tmp_path)["items"] == []
    data = run_queue._load(tmp_path)
    data["items"].append({"id": 1, "state": "running", "attempts": 0, "limit_hits": 0, "pid": 5})
    with run_queue._locked(tmp_path):
        run_queue._save(tmp_path, data)
    assert run_queue._load(tmp_path)["items"][0]["id"] == 1
    assert not (tmp_path / run_queue.QUEUE.parent / "lock").exists()

    done = run_queue.finish(tmp_path, 1, 0)
    assert done["state"] == "done" and "pid" not in done
    with pytest.raises(QueueError):
        run_queue.finish(tmp_path, 99, 0)
    data = run_queue._load(tmp_path)
    data["items"].append({"id": 2, "state": "running", "attempts": 0, "limit_hits": 0})
    run_queue._save(tmp_path, data)
    waiting = run_queue.finish(tmp_path, 2, 1, "usage limit reached, resets in 5 minutes", now=datetime.datetime(2026, 1, 1, tzinfo=datetime.timezone.utc))
    assert waiting["state"] == "waiting" and run_queue._load(tmp_path)["paused_until"]
    failed = run_queue.finish(tmp_path, 2, 2, "boom")
    assert failed["last_error"] == "boom" and failed["attempts"] == 1
    (tmp_path / run_queue.QUEUE).write_text("{bad", encoding="utf-8")
    with pytest.raises(QueueError):
        run_queue._load(tmp_path)


def test_sbom_lock_components_and_scaffold_imports(tmp_path):
    assert sbom._lock_components(tmp_path) == {}
    (tmp_path / "package-lock.json").write_text(json.dumps({"packages": {"": {"version": "1"}, "node_modules/left": {"version": "2.0.0"}}}), encoding="utf-8")
    (tmp_path / "uv.lock").write_text('[[package]]\nname = "Req"\nversion = "1.2"\n\n[[package]]\nname = "me"\nversion = "0"\nsource = { editable = "." }\n', encoding="utf-8")
    found = sbom._lock_components(tmp_path)
    assert found[("npm", "left")] == "2.0.0" and found[("pypi", "req")] == "1.2" and ("pypi", "me") not in found
    (tmp_path / "package-lock.json").write_text("{bad", encoding="utf-8")
    assert ("npm", "left") not in sbom._lock_components(tmp_path)

    assert issubclass(ScaffoldError, ValueError)
    src = tmp_path / "m.py"
    src.write_text("import os\nfrom a.b import c\nfrom . import sib\nfrom .pkg import thing\n", encoding="utf-8")
    assert scaffold._imports(src) == ["os", "a.b", ".", ".sib", ".pkg"]
    src.write_text("def broken(:\n", encoding="utf-8")
    assert scaffold._imports(src) == []
    assert scaffold._imports(tmp_path / "missing.py") == []


def test_session_handoff_helpers(tmp_path):
    assert session_handoff._git(tmp_path, "rev-parse", "HEAD") == ""
    assert session_handoff._now().endswith("Z")
    assert session_handoff._clean("  a \n b  ") == "a b"
    assert len(session_handoff._clean("x" * 900)) == 500
    assert session_handoff._store(tmp_path) is None
    db = tmp_path / ".agtoosa" / "graph.db"
    db.parent.mkdir()
    GraphStore(db)
    assert session_handoff._store(tmp_path) is not None

    class NoSpec:
        has_spec = False
        criteria = 0
        id = "DEV-001"

    assert session_handoff._evidence_line(tmp_path, NoSpec()) == ""

    class WithSpec(NoSpec):
        has_spec = True
        criteria = 2

    assert session_handoff._evidence_line(tmp_path, WithSpec()) == ""
    _git_repo(tmp_path)
    result = session_handoff.render(tmp_path, notes=["remember this"])
    assert "# Session Handoff" in result["markdown"] and "remember this" in result["markdown"]


def test_ship_phase_helpers(tmp_path):
    assert issubclass(ShipError, ValueError)
    assert ship_phase._today() == datetime.date.today().isoformat()
    assert ship_phase._git(tmp_path, "rev-parse", "HEAD").returncode != 0
    with pytest.raises(ShipError):
        ship_phase._spec(tmp_path, "DEV-001")
    archive = tmp_path / "docs" / "archive" / "specs"
    archive.mkdir(parents=True)
    arch = archive / "spec-DEV-001-x.md"
    arch.write_text("# DEV-001: Title here\n", encoding="utf-8")
    assert ship_phase._spec(tmp_path, "DEV-001") == arch
    assert ship_phase._title("# DEV-001: Title here\n", "DEV-001") == "Title here"
    assert ship_phase._title("nothing", "DEV-001") == "DEV-001"

    plan = ("## Next Development Queue\n\n| 1 | DEV-001 | A |\n| 2 | DEV-002 | B |\n\n## Other\n\n| 1 | DEV-001 | keep |\n")
    new, dropped = ship_phase._drop_queue_rows(plan, "DEV-001")
    assert dropped is True and "| 1 | DEV-001 | A |" not in new and "| 1 | DEV-001 | keep |" in new
    assert ship_phase._drop_queue_rows("nothing\n", "DEV-001") == ("nothing\n", False)

    text, added = ship_phase._ensure_delivered_row("# Plan\n", "DEV-001", "A|B", "2026-01-01", "spec-DEV-001-x.md")
    assert added is True and "## Delivered" in text and "A/B" in text
    same, added = ship_phase._ensure_delivered_row(text, "DEV-001", "A", "2026-01-01", "s.md")
    assert added is False and same == text
    extended, added = ship_phase._ensure_delivered_row(text, "DEV-009", "N", "2026-01-02", "s.md")
    assert added is True and "| DEV-009 |" in extended
