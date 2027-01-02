"""A tag is pushed only for a green merged commit, and the handoff does not wait (DEV-415)."""

import pytest

from agtoosa.workflow import ship_phase as sp

SHA = "a" * 40
GOOD = {"tag": "v1.2.0", "sha": SHA, "merged": True, "authorized": True, "checks": {"tests": "success", "gate": "success"},
        "required_checks": ["tests", "gate"], "unrelated_staged": False, "versions": ["1.2.0", "1.2.0"],
        "open_stories": [], "missing_evidence": []}


class Host:
    def __init__(self, existing="", push=True):
        self.tag, self.works, self.pushes, self.calls, self.seconds = existing, push, 0, [], 0

    def remote_tag(self, tag):
        self.calls.append("read")
        self.seconds += 1
        return self.tag

    def push_tag(self, tag, sha):
        self.calls.append("push")
        self.pushes += 1
        self.seconds += 2
        self.tag = sha if self.works else self.tag
        return self.works

    def workflow_url(self, tag):
        self.calls.append("url")
        return "https://example.invalid/actions"

    def wait_for_run(self):
        self.seconds += 600
        raise AssertionError("the handoff must not wait")


def test_the_handoff_returns_pending_without_waiting():
    # DEV-415 AC-2 AC-5
    host = Host()
    result = sp.hand_off(host, GOOD)
    assert result["outcome"] == "pending" and result["actions"] and result["tag"] == "v1.2.0"
    assert host.seconds < 10 and host.calls == ["read", "push", "url"]
    assert {"darwin-arm64", "windows-x86_64", "wheel", "vsix", "checksums"} <= set(result["required_assets"])
    assert sp.hand_off(Host(), {**GOOD, "publish": "synchronous"})["outcome"] == "follow the release guide"
    manual = Host()
    assert sp.hand_off(manual, {**GOOD, "publish": "manual"})["outcome"] == "manual follow-up" and manual.pushes == 0


@pytest.mark.parametrize("change", [
    {"authorized": False}, {"merged": False}, {"checks": {"tests": "failure", "gate": "success"}},
    {"checks": {"tests": "success"}}, {"checks": {}}, {"unrelated_staged": True}, {"versions": ["1.2.0", "1.1.0"]},
    {"open_stories": ["DEV-9"]}, {"missing_evidence": ["AC-1"]}, {"sha": ""},
])
def test_nothing_is_tagged_when_a_gate_is_missing_or_red(change):
    # DEV-415 AC-1 AC-5
    host = Host()
    assert sp.hand_off(host, {**GOOD, **change})["outcome"] == "blocked" and host.pushes == 0


def test_a_retry_never_moves_or_recreates_a_tag():
    # DEV-415 AC-1
    same = Host(existing=SHA)
    assert sp.hand_off(same, GOOD)["outcome"] == "pending" and same.pushes == 0
    other = Host(existing="b" * 40)
    assert "never moved" in sp.hand_off(other, GOOD)["reasons"][0] and other.pushes == 0
    failed = Host(push=False)
    assert sp.hand_off(failed, GOOD)["reasons"] == ["the tag push failed"]
