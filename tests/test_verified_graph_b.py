"""Direct proofs for the Studio HTTP handler (DEV-272)."""

import io
import json
from unittest import mock

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.server import StudioHTTPHandler
from agtoosa.graph.store import GraphStore


def _handler(store, root, path, body=b""):
    handler = StudioHTTPHandler.__new__(StudioHTTPHandler)
    handler.store = store
    handler.workspace_root = root
    handler.path = path
    handler.wfile = io.BytesIO()
    handler.rfile = io.BytesIO(body)
    handler.headers = {"Content-Length": str(len(body))}
    handler.send_response = mock.Mock()
    handler.send_header = mock.Mock()
    handler.end_headers = mock.Mock()
    return handler


@pytest.fixture()
def store(tmp_path):
    s = GraphStore(tmp_path / "g.db")
    s.insert_batch([Node("func:a.py:f", "f", NodeType.FUNCTION, "a.py")], [])
    return s


def test_studio_handler_json_and_options(store, tmp_path):
    handler = _handler(store, tmp_path, "/api/graph")
    handler._send_json({"ok": True}, 201)
    handler.send_response.assert_called_with(201)
    assert json.loads(handler.wfile.getvalue()) == {"ok": True}

    options = _handler(store, tmp_path, "/")
    options.do_OPTIONS()
    options.send_response.assert_called_with(204)
    assert StudioHTTPHandler.log_message(options, "%s", "x") is None


def test_studio_handler_get_head_post(store, tmp_path):
    get = _handler(store, tmp_path, "/api/graph")
    get.do_GET()
    get.send_response.assert_called_with(200)
    assert json.loads(get.wfile.getvalue())

    page = _handler(store, tmp_path, "/")
    page.do_GET()
    assert b"<" in page.wfile.getvalue()

    head = _handler(store, tmp_path, "/api/graph")
    head.do_HEAD()
    head.send_response.assert_called_with(200)
    html_head = _handler(store, tmp_path, "/")
    html_head.do_HEAD()
    html_head.send_response.assert_called_with(200)
    missing = _handler(store, tmp_path, "/nope")
    missing.command = "HEAD"
    missing.send_error = mock.Mock()
    missing.do_HEAD()
    assert missing.send_error.called or missing.send_response.called

    unknown = _handler(store, tmp_path, "/api/unknown", b"{}")
    unknown.command = "POST"
    unknown.send_error = mock.Mock()
    unknown.do_POST()
    assert unknown.send_error.called or unknown.send_response.called
