"""DEV-319: minimal direct tests for sync_safely, require_human and open_store."""

import io
import json

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.security import approvals
from agtoosa.workflow import plan_sync, project_state


_REAL_IDENTITY = approvals.caller_identity  # captured before conftest patches it


class _Tty(io.StringIO):
    def __init__(self, tty):
        super().__init__()
        self._tty = tty

    def isatty(self):
        return self._tty


def test_sync_safely_returns_result(monkeypatch, tmp_path):  # AC-1
    monkeypatch.setattr(plan_sync, "sync", lambda root, trigger: {"written": False})
    assert plan_sync.sync_safely(tmp_path, "t") == {"written": False}


def test_sync_safely_failure_logs_and_returns_none(monkeypatch, tmp_path, capsys):  # AC-1
    def boom(root, trigger):
        raise RuntimeError("bad plan")

    monkeypatch.setattr(plan_sync, "sync", boom)
    assert plan_sync.sync_safely(tmp_path, "t") is None
    assert "bad plan" in capsys.readouterr().err
    entry = json.loads((tmp_path / plan_sync.LOG).read_text(encoding="utf-8").splitlines()[-1])
    assert entry["outcome"] == "failed" and entry["trigger"] == "t"


def _clear_markers(monkeypatch):
    monkeypatch.setattr(approvals, "caller_identity", _REAL_IDENTITY)
    for name in approvals.AGENT_ENV_MARKERS:
        monkeypatch.delenv(name, raising=False)


def test_require_human_allows_interactive_person(monkeypatch):  # AC-2
    _clear_markers(monkeypatch)
    monkeypatch.setattr("sys.stdin", _Tty(True))
    monkeypatch.setattr("sys.stdout", _Tty(True))
    assert approvals.require_human() is None


def test_require_human_refuses_agent_or_no_tty(monkeypatch):  # AC-2, AC-4 (refusals stay refused)
    _clear_markers(monkeypatch)
    monkeypatch.setattr("sys.stdin", _Tty(False))
    monkeypatch.setattr("sys.stdout", _Tty(True))
    with pytest.raises(approvals.ApprovalError):
        approvals.require_human()
    monkeypatch.setattr("sys.stdin", _Tty(True))
    monkeypatch.setenv(approvals.AGENT_ENV_MARKERS[0], "1")
    with pytest.raises(approvals.ApprovalError):
        approvals.require_human()


def test_open_store_none_then_store(tmp_path):  # AC-3
    assert project_state.open_store(tmp_path) is None
    db = tmp_path / project_state.DB_PATH
    db.parent.mkdir(parents=True)
    GraphStore(db)
    assert isinstance(project_state.open_store(tmp_path), GraphStore)
