"""Regression checks for publication and recovery."""

import os

import pytest

from agtoosa.workflow import release_transaction as rt


def test_staging_detects_changed_input(tmp_path):  # DEV-370 AC-1
    (tmp_path / "docs").mkdir()
    plan, log = tmp_path / "docs/plan", tmp_path / "CHANGELOG.md"
    plan.write_bytes(b"old")
    with rt.ReleaseTransaction(tmp_path) as tx:
        tx.write(log, "new")
        tx.write(plan, "updated")
        assert not log.exists() and plan.read_bytes() == b"old"
        plan.write_bytes(b"editor")
        with pytest.raises(ValueError, match="concurrent"):
            tx.commit()
    assert plan.read_bytes() == b"editor" and not log.exists()


def test_archive_and_plan(tmp_path):  # DEV-370 AC-2
    (tmp_path / "docs").mkdir()
    source, target = tmp_path / "docs/spec", tmp_path / "docs/archive/spec"
    source.write_bytes(b"ready")
    with rt.ReleaseTransaction(tmp_path) as tx:
        tx.archive(source, target, "shipped")
        tx.write(tmp_path / "docs/plan", "archive/spec")
        tx.write(tmp_path / "CHANGELOG.md", "entry")
        tx.commit()
    assert not source.exists() and target.read_bytes() == b"shipped"
    assert (tmp_path / "docs/plan").read_bytes() == b"archive/spec"
    assert (tmp_path / "CHANGELOG.md").read_bytes() == b"entry"


@pytest.mark.parametrize("position", range(4))
def test_failure_after_each_publication(tmp_path, monkeypatch, position):  # DEV-370 AC-3
    (tmp_path / "docs").mkdir()
    source, target = tmp_path / "docs/spec", tmp_path / "docs/archive/spec"
    plan, log = tmp_path / "docs/plan", tmp_path / "CHANGELOG.md"
    source.write_bytes(b"ready")
    source.chmod(0o644)
    plan.write_bytes(b"spec")
    publish = rt._publish
    calls = []

    def fail(*args):
        publish(*args)
        calls.append(args[0])
        if len(calls) == position + 1:
            raise OSError("interrupted")

    monkeypatch.setattr(rt, "_publish", fail)
    for attempt in range(2):
        with rt.ReleaseTransaction(tmp_path) as tx:
            tx.write(log, tx.read(log) + "entry")
            tx.archive(source, target, "shipped")
            tx.write(plan, "docs/archive/spec")
            if not attempt:
                with pytest.raises(OSError, match="interrupted"):
                    tx.commit()
                assert not log.exists() and not target.exists()
                assert source.read_bytes() == b"ready" and plan.read_bytes() == b"spec"
                if os.name != "nt":
                    assert source.stat().st_mode & 0o777 == 0o644
            else:
                tx.commit()
    assert log.read_bytes() == b"entry" and not source.exists()
    assert (tmp_path / plan.read_text()).read_bytes() == b"shipped"
    if os.name != "nt":
        assert target.stat().st_mode & 0o777 == 0o644


@pytest.mark.parametrize("delete_source", [True, False])
def test_mid_release_edit_is_not_rolled_back(tmp_path, monkeypatch, delete_source):  # DEV-370 AC-3
    docs = tmp_path / "docs"
    docs.mkdir()
    source, target = docs / "spec", docs / "archive/spec"
    plan, log = docs / "plan", tmp_path / "CHANGELOG.md"
    source.write_bytes(b"ready")
    plan.write_bytes(b"old")
    publish = rt._publish

    def edit(path, *args):
        if path == (source if delete_source else plan):
            monkeypatch.setattr(rt, "_publish", publish)
            if delete_source:
                source.unlink()
            else:
                plan.write_bytes(b"editor")
        publish(path, *args)

    monkeypatch.setattr(rt, "_publish", edit)
    with rt.ReleaseTransaction(tmp_path) as tx:
        tx.write(log, "entry")
        tx.archive(source, target, "done")
        tx.write(plan, "release")
        with pytest.raises(rt.ConcurrentEdit):
            tx.commit()
    assert not log.exists() and not target.exists()
    assert source.exists() != delete_source
    with rt.ReleaseTransaction(tmp_path) as tx:
        tx.write(plan, tx.read(plan) + " shipped")
        tx.commit()
    assert plan.read_bytes() == (b"old shipped" if delete_source else b"editor shipped")


def test_recovery_restarts_after_rollback_interruption(tmp_path, monkeypatch):  # DEV-370 AC-3
    log = tmp_path / "CHANGELOG.md"
    log.write_bytes(b"before")
    publish = rt._publish

    def interrupt(path, old, new, mode):
        if new == b"after":
            publish(path, old, new, mode)
        raise OSError("offline")

    with monkeypatch.context() as patch:
        patch.setattr(rt, "_publish", interrupt)
        with rt.ReleaseTransaction(tmp_path) as tx:
            tx.write(log, "after")
            with pytest.raises(OSError, match="offline"):
                tx.commit()
    assert log.read_bytes() == b"after"
    with rt.ReleaseTransaction(tmp_path) as tx:
        assert tx.read(log) == "before"
        tx.write(log, "after")
        tx.commit()
    assert log.read_bytes() == b"after"


@pytest.mark.parametrize("position", range(5))
def test_ship_retry_with_real_plan_and_sbom(tmp_path, monkeypatch, position):  # DEV-370 AC-3
    from agtoosa.workflow import sbom, ship_phase

    docs = tmp_path / "docs"
    (docs / "specs").mkdir(parents=True)
    source = docs / "specs/spec-DEV-123-fix.md"
    source.write_bytes(b"# DEV-123: Fix\n\n> **Status:** Ready\n")
    plan, log = docs / "Master-Plan.md", tmp_path / "CHANGELOG.md"
    plan.write_bytes(b"# Plan\n\n| DEV-123 | Fix | Ready | [spec](specs/spec-DEV-123-fix.md) |\n")
    original = plan.read_bytes(), source.read_bytes()
    target = docs / "archive/specs" / source.name
    report = docs / "releases/sbom-DEV-123.cdx.json"
    monkeypatch.setattr(ship_phase, "readiness", lambda *args: [])
    monkeypatch.setattr(sbom, "build", lambda *a, **kw: {"components": [{"name": "lib"}]})
    publish = rt._publish

    def fail(path, *args):
        publish(path, *args)
        if path == (log, target, source, plan, report)[position]:
            monkeypatch.setattr(rt, "_publish", publish)
            raise OSError("interrupted")

    monkeypatch.setattr(rt, "_publish", fail)
    with pytest.raises(ship_phase.ShipError, match="interrupted"):
        ship_phase.release(tmp_path, "DEV-123")
    assert (plan.read_bytes(), source.read_bytes()) == original
    assert not any(p.exists() for p in (target, report, log))
    ship_phase.release(tmp_path, "DEV-123")
    assert log.read_bytes().count(b"DEV-123:") == 1
    assert f"(archive/specs/{source.name})" in plan.read_text(encoding="utf-8")
    assert report.exists() and target.exists() and not source.exists()
