"""Offline contract and lane tests for DEV-384."""

import json
import subprocess
import sys
from io import BytesIO
from unittest.mock import Mock

import pytest

from agtoosa.workflow import hybrid_agents as h


def request(path, prompt="Review", seconds=10):
    return h.AgentRequest("run", "DEV-384", "WP-1", 1, prompt, path, 10000, seconds)


def external(host=""):
    return h.PrivacyPolicy("external", True, ("test",), (host,))


def response(text):
    return {"choices": [{"message": {"content": text}}], "usage": {"total_tokens": 100}}


# DEV-384 AC-1
@pytest.mark.parametrize("kind,host,header", [
    ("openai", "api.openai.com", "Authorization"),
    ("anthropic", "api.anthropic.com", "x-api-key"),
    ("gemini", "generativelanguage.googleapis.com", "x-goog-api-key"),
    ("openrouter", "openrouter.ai", "Authorization"),
    ("custom", "example.test:8443", "Authorization"),
    ("local", "127.0.0.1:11434", "Authorization"),
])
def test_native_contract(monkeypatch, tmp_path, kind, host, header):
    monkeypatch.setenv("TEST_MODEL_KEY", "dummy-sentinel")
    endpoint = "https://example.test:8443/v1/chat/completions" if kind == "custom" else ""
    provider = h.Provider("test", kind, "model", endpoint, "env:TEST_MODEL_KEY")
    adapter = h.HybridAdapter(provider, external(host))
    assert adapter.eligible()
    answer = "hello dummy-sentinel"
    data = response(answer)
    if kind == "anthropic":
        data = {"content": [{"text": answer}], "usage": {"input_tokens": 60, "output_tokens": 40}}
    if kind == "gemini":
        data = {"candidates": [{"content": {"parts": [{"text": answer}]}}],
                "usageMetadata": {"totalTokenCount": 100}}
    conn = Mock()
    reply = BytesIO(json.dumps(data).encode())
    reply.status = 200
    conn.return_value.getresponse.return_value = reply
    monkeypatch.setattr(h.http.client, "HTTPSConnection", conn)
    monkeypatch.setattr(h.http.client, "HTTPConnection", conn)
    result = adapter.run(request(tmp_path, "dummy-sentinel password=hiddenpassword"))
    assert result == h.AgentResult(0, "hello [REDACTED]", 100)
    assert conn.call_args.args[0] == host.split(":")[0]
    method, path, body, headers = conn.return_value.request.call_args.args
    assert method == "POST" and "dummy-sentinel" in headers[header]
    assert "dummy-sentinel" not in path + body and "hiddenpassword" not in body
    assert "model" in body + path and "REDACTED" in body


# DEV-384 AC-2
@pytest.mark.parametrize("policy", [
    h.PrivacyPolicy(), h.PrivacyPolicy("restricted", True, ("test",), ("api.openai.com",)),
    h.PrivacyPolicy("external", False, ("test",), ("api.openai.com",)),
    h.PrivacyPolicy("external", True, ("other",), ("api.openai.com",)),
    external("api.openai.com.example.test"), h.PrivacyPolicy("bad"),
])
def test_no_egress(monkeypatch, tmp_path, policy):
    monkeypatch.setenv("TEST_MODEL_KEY", "dummy-sentinel")
    monkeypatch.setattr(h, "_post", lambda *a: pytest.fail("unexpected network access"))
    adapter = h.HybridAdapter(h.Provider("test", "openai", "model", credential="env:TEST_MODEL_KEY"), policy)
    assert not adapter.eligible() and adapter.run(request(tmp_path)).exit_code


@pytest.mark.parametrize("url", ["http://localhost/api", "https://remote.test/api",
                                 "http://127.0.0.1@remote.test/api", "http://127.0.0.1/api?key=foo"])
def test_local_requires_literal_loopback(url):
    assert not h.HybridAdapter(h.Provider("test", "local", "model", url)).eligible()


def test_fail_closed(monkeypatch, tmp_path):
    monkeypatch.delenv("TEST_MODEL_KEY", raising=False)
    for handle in ("env:TEST_MODEL_KEY", "literal-value"):
        assert not h.HybridAdapter(h.Provider("test", "local", "m", credential=handle)).eligible()
    provider = h.Provider("test", "local", "m")
    assert not h.HybridAdapter(provider, h.PrivacyPolicy("restricted")).eligible()
    adapter = h.HybridAdapter(provider, h.PrivacyPolicy("restricted", allowed_providers=("test",)))
    assert adapter.eligible()
    for status, body in [(200, b"x" * (h.MAX_BYTES + 1)), (302, b""), (429, b""), (200, b"{}")]:
        conn = Mock()
        reply = BytesIO(body)
        reply.status = status
        conn.return_value.getresponse.return_value = reply
        monkeypatch.setattr(h.http.client, "HTTPConnection", conn)
        result = adapter.run(request(tmp_path))
        assert result.exit_code and conn.call_count == 1
        assert ("rate limit" in result.output) == (status == 429)


# DEV-384 AC-1, DEV-384 AC-2
def test_command(tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_MODEL_KEY", "not-inherited")
    def cli(code):
        return h.Provider("test", "command", argv=(sys.executable, "-c", code))
    provider = cli("import sys,os; assert 'TEST_MODEL_KEY' not in os.environ; print(sys.stdin.read())")
    assert not h.HybridAdapter(provider).eligible()
    adapter = h.HybridAdapter(provider, external())
    result = adapter.run(request(tmp_path, "password=hiddenpassword"))
    assert result.exit_code == 0 and result.output.strip() == "password=[REDACTED]"
    assert h.HybridAdapter(cli("print('a'*300000)"), external()).run(request(tmp_path)).exit_code
    assert h.HybridAdapter(cli("import time;time.sleep(5)"), external()).run(request(tmp_path, seconds=.1)).timed_out


def test_a_stopped_command_is_a_timeout_before_the_clock_says_so(tmp_path, monkeypatch):  # DEV-403 AC-1
    def cli(code):
        return h.HybridAdapter(h.Provider("test", "command", argv=(sys.executable, "-c", code)), external())
    monkeypatch.setattr(h, "time", type("Clock", (), {"monotonic": staticmethod(lambda: 0.0)}))
    result = cli("import time;time.sleep(5)").run(request(tmp_path, seconds=.1))
    assert result.timed_out and result.exit_code == 124
    failed = cli("raise SystemExit(3)").run(request(tmp_path))
    assert not failed.timed_out and failed.exit_code == 1


@pytest.fixture
def lane(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True)
    git("init")
    (tmp_path / "a.txt").write_text("old\n")
    git("add", "a.txt")
    git("-c", "user.email=test@example.test", "-c", "user.name=Test", "commit", "-m", "base")
    git("worktree", "add", "--detach", "lane", "HEAD")
    return tmp_path / "lane"


PATCH = "--- a/a.txt\n+++ b/a.txt\n@@ -1 +1 @@\n-old\n+new\n"


# DEV-391 AC-1, DEV-391 AC-2
@pytest.mark.parametrize("outside", [False, True])
def test_windows_command_transport_validates_entire_patch(lane, outside):
    text = PATCH
    if outside:
        text += "--- /dev/null\n+++ b/outside.txt\n@@ -0,0 +1 @@\n+outside\n"
    wire = (text + "\n").replace("\n", "\r\n").encode()
    argv = (sys.executable, "-c", f"import sys; sys.stdout.buffer.write({wire!r})")
    adapter = h.HybridAdapter(h.Provider("test", "command", argv=argv), external(), owned_files=("a.txt",))
    result = adapter.run(request(lane))
    assert (result.exit_code == 0) == (not outside)
    assert (lane / "a.txt").read_text(encoding="utf-8") == ("old\n" if outside else "new\n")
    assert not (lane / "outside.txt").exists()


# DEV-384 AC-2
def test_verified_owned_patch(monkeypatch, lane):
    adapter = h.HybridAdapter(h.Provider("test", "local", "model"), owned_files=("a.txt", ".env"))
    monkeypatch.setattr(h, "_post", lambda *a: response(PATCH))
    assert adapter.run(request(lane.parent)).exit_code
    assert adapter.run(request(lane)).exit_code == 0
    assert (lane / "a.txt").read_text() == "new\n"
    assert (lane.parent / "a.txt").read_text() == "old\n"
    assert adapter.run(request(lane)).exit_code  # stale patch


@pytest.mark.parametrize("target", ["outside", "../a.txt", ".env", ".git/config"])
def test_multi_path_rejected_atomically(lane, monkeypatch, target):
    patch = PATCH + f"--- /dev/null\n+++ b/{target}\n@@ -0,0 +1 @@\n+new\n"
    monkeypatch.setattr(h, "_post", lambda *a: response(patch))
    adapter = h.HybridAdapter(h.Provider("test", "local", "model"), owned_files=("a.txt", ".env"))
    assert adapter.run(request(lane)).exit_code
    assert (lane / "a.txt").read_text() == "old\n"
    assert not (lane / "outside").exists()
