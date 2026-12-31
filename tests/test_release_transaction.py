"""Regression checks for publication and recovery."""

import pytest

from agtoosa.workflow import release_transaction as rt


def test_staging_detects_changed_input(tmp_path):  # DEV-370 AC-1
    plan, log = tmp_path / "plan", tmp_path / "log"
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
    source, target = tmp_path / "spec", tmp_path / "archive/spec"
    source.write_bytes(b"ready")
    with rt.ReleaseTransaction(tmp_path) as tx:
        tx.archive(source, target, "shipped")
        tx.write(tmp_path / "plan", "archive/spec")
        tx.write(tmp_path / "log", "entry")
        tx.commit()
    assert not source.exists() and target.read_bytes() == b"shipped"
    assert (tmp_path / "plan").read_bytes() == b"archive/spec"
    assert (tmp_path / "log").read_bytes() == b"entry"


@pytest.mark.parametrize("position", range(4))
def test_failure_after_each_publication(tmp_path, monkeypatch, position):  # DEV-370 AC-3
    source, target = tmp_path / "spec", tmp_path / "archive/spec"
    plan, log = tmp_path / "plan", tmp_path / "log"
    source.write_bytes(b"ready")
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
            tx.write(plan, "archive/spec")
            if not attempt:
                with pytest.raises(OSError, match="interrupted"):
                    tx.commit()
                assert not log.exists() and not target.exists()
                assert source.read_bytes() == b"ready" and plan.read_bytes() == b"spec"
            else:
                tx.commit()
    assert log.read_bytes() == b"entry" and not source.exists()
    assert (tmp_path / plan.read_text()).read_bytes() == b"shipped"
