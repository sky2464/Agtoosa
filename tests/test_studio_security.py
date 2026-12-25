"""Studio API refuses cross-site requests and writes outside the workspace."""

import io
import json
import threading
import urllib.error
import urllib.request
from unittest import mock

import pytest

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.server import StudioHTTPHandler, run_studio_server
from agtoosa.graph.store import GraphStore
from agtoosa.refactor.engine import PatchAction, PatchPlan, RefactorEngine, UnsafePathError

SOURCE = "def zombie():\n    return 'dead'\n\ndef keep():\n    return 1\n"
TOKENS = {}
PRUNE = {"path": "svc.py", "name": "zombie", "start_line": 1, "end_line": 2}


@pytest.fixture()
def studio(tmp_path):
    root = tmp_path / "ws"
    (root / ".agtoosa").mkdir(parents=True)
    (root / ".git" / "hooks").mkdir(parents=True)
    (root / "svc.py").write_text(SOURCE, encoding="utf-8")
    store = GraphStore(root / ".agtoosa" / "graph.db")
    store.insert_batch([Node("func:svc.py:zombie", "zombie", NodeType.FUNCTION, "svc.py", start_line=1, end_line=2)], [])
    server = run_studio_server(store, root, port=0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    TOKENS[server.server_address[1]] = server.session_token
    yield root, server.server_address[1]
    server.shutdown()
    server.server_close()


def call(port, path, payload=None, headers=None, raw=None):
    data = raw if raw is not None else (json.dumps(payload).encode() if payload is not None else None)
    sent = {"Content-Type": "application/json"} if data is not None else {}
    if port in TOKENS:
        sent["X-Agtoosa-Token"] = TOKENS[port]
    sent.update(headers or {})
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, headers=sent)
    try:
        with urllib.request.urlopen(req) as resp:
            return resp.status, resp.headers, resp.read()
    except urllib.error.HTTPError as err:
        return err.code, err.headers, err.read()


# DEV-292 AC-1: only Studio's own pages on this machine may read or change anything
@pytest.mark.parametrize("headers", [
    {"Origin": "https://evil.example"},
    {"Origin": "null"},
    {"Origin": "http://127.0.0.1:1"},
    {"Host": "evil.example"},
])
def test_untrusted_post_changes_nothing(studio, headers):
    root, port = studio
    status, _, _ = call(port, "/api/refactor/prune", PRUNE, headers)
    assert status == 403
    assert (root / "svc.py").read_text(encoding="utf-8") == SOURCE


@pytest.mark.parametrize("path", ["/", "/api/graph"])
@pytest.mark.parametrize("headers", [{"Host": "evil.example"}, {"Origin": "https://evil.example"}])
def test_untrusted_get_is_refused(studio, path, headers):
    _, port = studio
    status, _, body = call(port, path, headers=headers)
    assert status == 403
    assert b"zombie" not in body


def test_non_json_content_type_is_refused(studio):
    root, port = studio
    status, _, _ = call(port, "/api/refactor/prune", PRUNE, {"Content-Type": "text/plain"})
    assert status == 415
    assert (root / "svc.py").read_text(encoding="utf-8") == SOURCE


def test_read_only_studio_applies_the_same_checks_and_refuses_changes(tmp_path):
    (tmp_path / "svc.py").write_text(SOURCE, encoding="utf-8")
    server = run_studio_server(GraphStore(tmp_path / ".agtoosa" / "graph.db"), tmp_path, port=0, read_only=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        port = server.server_address[1]
        TOKENS[port] = server.session_token
        status, _, body = call(port, "/api/refactor/prune", PRUNE)
        assert status == 403 and b"read-only" in body
        status, _, body = call(port, "/api/refactor/prune", PRUNE, {"Origin": "https://evil.example"})
        assert status == 403 and b"cross-origin" in body
        assert call(port, "/api/graph", headers={"Host": "evil.example"})[0] == 403
        assert (tmp_path / "svc.py").read_text(encoding="utf-8") == SOURCE
    finally:
        server.shutdown()
        server.server_close()


def test_no_cross_origin_access_header(studio):
    _, port = studio
    _, headers, _ = call(port, "/api/graph")
    assert headers.get("Access-Control-Allow-Origin") is None


@pytest.mark.parametrize("name", ["127.0.0.1", "localhost"])
def test_same_origin_post_is_allowed(studio, name):
    _, port = studio
    headers = {"Host": f"{name}:{port}", "Origin": f"http://{name}:{port}"}
    status, _, body = call(port, "/api/refactor/prune", PRUNE, headers)
    assert status == 200
    assert json.loads(body)["status"] == "applied"


# DEV-292 AC-2: no write leaves the workspace or touches protected folders
@pytest.mark.parametrize("target", ["../outside.sh", ".git/hooks/pre-commit", ".agtoosa/policy.yml"])
@pytest.mark.parametrize("dry_run", [False, True])
def test_decouple_cannot_leave_workspace_or_touch_protected_state(studio, target, dry_run):
    root, port = studio
    payload = {"proposed_interface_name": "X", "generated_code_stub": "echo pwned", "target_path": target,
               "dry_run": dry_run}
    status, _, _ = call(port, "/api/refactor/decouple", payload)
    assert status == 400
    assert not (root / target).exists()


@pytest.mark.parametrize("raw", [b"[1, 2]", b'"x"', b"{not json"])
def test_bad_body_gets_an_error_reply(studio, raw):
    _, port = studio
    status, _, _ = call(port, "/api/refactor/prune", raw=raw)
    assert status == 400


def test_hostile_symbol_name_cannot_move_the_backup(studio):
    root, port = studio
    status, _, body = call(port, "/api/refactor/prune", dict(PRUNE, name="../../../escape"))
    assert status == 409  # no function has that name, so nothing is backed up either
    assert json.loads(body)["deleted"] == []
    assert not (root / ".agtoosa" / "refactor_backups").exists()
    assert not list(root.parent.glob("**/escape*"))


def test_write_from_another_machine_is_refused(tmp_path):
    handler = StudioHTTPHandler.__new__(StudioHTTPHandler)
    body = json.dumps(PRUNE).encode()
    handler.workspace_root = tmp_path
    handler.path = "/api/refactor/prune"
    handler.bound_host = "0.0.0.0"
    handler.client_address = ("192.168.1.20", 50000)
    handler.headers = {"Content-Length": str(len(body)), "Content-Type": "application/json",
                       "Host": "192.168.1.5:8080"}
    handler.rfile, handler.wfile = io.BytesIO(body), io.BytesIO()
    handler.send_response, handler.send_header, handler.end_headers = mock.Mock(), mock.Mock(), mock.Mock()
    handler.do_POST()
    handler.send_response.assert_called_with(403)


def _plan(path, plan_id="p1"):
    return PatchPlan(plan_id=plan_id, description="d",
                     actions=[PatchAction("INSERT_INTERFACE", path, "X", code_content="x = 1")])


def test_engine_rejects_unsafe_paths(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    (tmp_path / "elsewhere").mkdir()
    (root / "link").symlink_to(tmp_path / "elsewhere")
    engine = RefactorEngine(root)
    for path in ["../a.py", str(tmp_path / "a.py"), "link/a.py", ".git/config"]:
        with pytest.raises(UnsafePathError):
            engine.apply_plan(_plan(path))
    with pytest.raises(UnsafePathError):
        engine.apply_plan(_plan("ok.py", plan_id="../../p"))
    assert not list((tmp_path / "elsewhere").iterdir())


def test_rollback_ignores_backup_ids_and_manifests_that_escape(tmp_path):
    root = tmp_path / "ws"
    root.mkdir()
    victim = tmp_path / "victim.txt"
    victim.write_text("keep", encoding="utf-8")
    engine = RefactorEngine(root)
    assert engine.rollback("../..") is False
    snapshot = engine.backups_dir / "tampered"
    snapshot.mkdir(parents=True)
    (snapshot / "manifest.json").write_text(json.dumps({"files": [{"path": "../victim.txt", "existed": False}]}),
                                            encoding="utf-8")
    assert engine.rollback("tampered") is False
    assert victim.read_text(encoding="utf-8") == "keep"
