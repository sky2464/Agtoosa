"""Shared fixtures: isolate the approval signing key and let ordinary tests act as a human.

Tests that exercise the identity check itself patch ``caller_identity`` back (see
tests/test_approvals.py).
"""

import pytest

from agtoosa.security import approvals


@pytest.fixture(autouse=True)
def _approval_sandbox(tmp_path_factory, monkeypatch):
    key = tmp_path_factory.mktemp("approval-key") / "approval.key"
    monkeypatch.setattr(approvals, "_key_path", lambda: key)
    monkeypatch.setattr(approvals, "caller_identity", lambda *, from_hook=False: approvals.HOOK if from_hook else approvals.HUMAN)
