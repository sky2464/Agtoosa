"""DEV-295: Studio changes and run data need the token made for this launch."""

import json
import re
import threading
import urllib.error
import urllib.request
from argparse import Namespace
from pathlib import Path
from unittest import mock

import pytest

from agtoosa.cli.graph_cmd import cmd_graph_view
from agtoosa.core.model import Node, NodeType
from agtoosa.graph import server as studio_server
from agtoosa.graph.store import GraphStore

SOURCE = "def zombie():\n    return 'dead'\n\ndef keep():\n    return 1\n"
# Each body would change the workspace or be accepted if the token check let it through.
WRITES = {
    "/api/refactor/prune": {"path": "svc.py", "name": "zombie", "start_line": 1, "end_line": 2},
    "/api/refactor/decouple": {"proposed_interface_name": "X", "generated_code_stub": "x = 1",
                               "target_path": "iface.py"},
    "/api/refactor/rollback": {"backup_id": "missing"},
    "/api/agent/enforce": {"with_git_hooks": False},
}


def _workspace(root: Path) -> GraphStore:
    (root / ".agtoosa").mkdir(parents=True)
    (root / "svc.py").write_text(SOURCE, encoding="utf-8")
    store = GraphStore(root / ".agtoosa" / "graph.db")
    store.insert_batch([Node("func:svc.py:zombie", "zombie", NodeType.FUNCTION, "svc.py", start_line=1, end_line=2)], [])
    return store


def _start(store, root, **kwargs):
    server = studio_server.run_studio_server(store, root, port=0, **kwargs)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def _stop(server):
    server.shutdown()
    server.server_close()


@pytest.fixture()
def studio(tmp_path):
    root = tmp_path / "ws"
    server = _start(_workspace(root), root)
    yield root, server
    _stop(server)


def _call(server, path, payload=None, token=None):
    headers = {"Content-Type": "application/json"} if payload is not None else {}
    if token is not None:
        headers["X-Agtoosa-Token"] = token
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(f"http://127.0.0.1:{server.server_address[1]}{path}", data=data, headers=headers)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.read()


def _files(root: Path):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in root.rglob("*") if p.is_file() and not p.name.startswith("graph.db")}


# DEV-295 AC-1
def test_each_launch_gets_its_own_long_token_that_is_never_written(studio, tmp_path):
    root, server = studio
    other_root = tmp_path / "other"
    other = _start(_workspace(other_root), other_root)
    try:
        assert len(server.session_token) >= 43  # 32 random bytes, base64url
        assert server.session_token != other.session_token
        assert _call(server, "/api/refactor/prune", WRITES["/api/refactor/prune"], server.session_token)[0] == 200
        for content in _files(root).values():
            assert server.session_token.encode() not in content
    finally:
        _stop(other)


# DEV-295 AC-2
@pytest.mark.parametrize("path", sorted(WRITES))
@pytest.mark.parametrize("token", [None, "", "wrong", "é" * 43])
def test_every_write_is_refused_without_the_token(studio, path, token):
    root, server = studio
    before = _files(root)
    status, body = _call(server, path, WRITES[path], token)
    assert status == 401
    assert json.loads(body)["error"] == studio_server.TOKEN_REFUSAL
    assert _files(root) == before


@pytest.mark.parametrize("path", sorted(WRITES))
def test_every_write_is_accepted_with_the_token(studio, path):
    _, server = studio
    assert _call(server, path, WRITES[path], server.session_token)[0] == 200


def test_token_from_an_earlier_launch_is_refused(tmp_path):
    store = _workspace(tmp_path / "ws")
    first = _start(store, tmp_path / "ws")
    old = first.session_token
    _stop(first)
    second = _start(store, tmp_path / "ws")
    try:
        assert _call(second, "/api/refactor/prune", WRITES["/api/refactor/prune"], old)[0] == 401
        assert (tmp_path / "ws" / "svc.py").read_text(encoding="utf-8") == SOURCE
    finally:
        _stop(second)


@pytest.mark.parametrize("path", ["/api/refactor/backups", "/api/runs", "/api/approvals"])
def test_protected_reads_need_the_token(studio, path):
    _, server = studio
    assert _call(server, path)[0] == 401
    assert _call(server, path, token="wrong")[0] == 401
    assert _call(server, path, token=server.session_token)[0] in (200, 404)


# DEV-295 AC-3
def test_served_pages_never_contain_the_token(studio):
    _, server = studio
    for path in ["/", "/graph_view.html", "/api/graph"]:
        status, body = _call(server, path, token=server.session_token)
        assert status == 200
        assert server.session_token.encode() not in body


def test_printed_and_opened_link_carries_the_token_in_the_fragment(tmp_path, capsys):
    _workspace(tmp_path)
    fake = mock.Mock(session_token="secret-token", server_address=("127.0.0.1", 9999))
    fake.serve_forever.side_effect = KeyboardInterrupt
    args = Namespace(serve=True, open=True, port=8080, host="127.0.0.1", strict_port=False, output=None, filter=None)
    with mock.patch.object(studio_server, "run_studio_server", return_value=fake), \
            mock.patch("webbrowser.open") as opened:
        assert cmd_graph_view(args, tmp_path) == 0
    opened.assert_called_once_with("http://127.0.0.1:9999/#token=secret-token")
    out = capsys.readouterr().out
    assert "http://127.0.0.1:9999/#token=secret-token" in out
    assert "?token" not in out


# DEV-295 AC-4
def test_page_without_a_token_still_browses_and_is_told_why_it_cannot_change(studio):
    _, server = studio
    status, page = _call(server, "/")
    assert status == 200 and b'id="studio-session-notice"' in page
    assert b"Changes need the link Studio printed" in page
    assert _call(server, "/api/graph")[0] == 200
    assert json.loads(_call(server, "/api/studio/session")[1]) == {"read_only": False, "authorized": False, "runs": False}
    session = _call(server, "/api/studio/session", token=server.session_token)[1]
    assert json.loads(session)["authorized"] is True


def test_every_page_request_that_writes_uses_the_shared_helper():
    web = Path(studio_server.__file__).parent / "web" / "js"
    for script in web.glob("*.js"):
        if script.name != "session.js":
            assert not re.search(r"(?<![A-Za-z])fetch\(", script.read_text(encoding="utf-8")), script.name


# DEV-295 AC-5
def test_threat_model_states_what_the_token_does_not_stop():
    doc = (Path(__file__).resolve().parents[1] / "docs" / "threat-model-approvals.md").read_text(encoding="utf-8")
    section = doc.split("## Studio session token (DEV-295)")[1]
    for reader in ("terminal", "browser", "memory"):
        assert reader in section.split("does **not** stop")[1]
