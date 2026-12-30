"""A large graph must not leave the browser on a blank tab, and a reload must not rebuild the page."""

import threading
import urllib.request

import pytest

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.page_cache import StudioPageCache
from agtoosa.graph.server import run_studio_server
from agtoosa.graph.store import GraphStore


@pytest.fixture
def workspace(tmp_path):
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    (tmp_path / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    store.insert_batch([Node("func:a.py:f", "f", NodeType.FUNCTION, "a.py")], [])
    store.set_fingerprint("a.py", "h", 1.0, 1)
    (tmp_path / "web").mkdir()
    return tmp_path, store


def make_cache(workspace, render):
    root, store = workspace
    return StudioPageCache(store, root, root / "web", render)


def counting(builds):
    def render():
        builds.append(1)
        return f"page {len(builds)}"
    return render


def test_a_reload_reuses_the_page_until_a_source_changes(workspace):
    """DEV-341 AC-1"""
    root, store = workspace
    builds = []
    cache = make_cache(workspace, counting(builds))
    assert [cache.current_page(30), cache.current_page(30)] == [b"page 1", b"page 1"]

    (root / "a.py").write_text("def renamed():\n    return 1\n", encoding="utf-8")
    assert cache.current_page(30) == b"page 2"
    store.insert_batch([Node("func:a.py:g", "g", NodeType.FUNCTION, "a.py")], [])
    assert cache.current_page(30) == b"page 3"


def test_a_slow_build_answers_at_once_and_is_built_only_once(workspace):
    """DEV-341 AC-1 AC-2"""
    root, _ = workspace
    release, builds = threading.Event(), []

    def render():
        builds.append(1)
        release.wait(30)
        return "ready"

    cache = make_cache(workspace, render)
    cache.warm_page()
    assert cache.current_page(0.01) is None and cache.current_page(0.01) is None
    # A file that changes during the build must not send the waiting browser round again.
    (root / "a.py").write_text("changed = True\n", encoding="utf-8")
    release.set()
    assert cache.current_page(30) == b"ready"
    assert len(builds) == 1


def test_a_failed_build_is_reported_and_tried_again(workspace):
    """DEV-341 AC-2"""
    replies = iter([ValueError("broken graph"), "fine"])

    def render():
        reply = next(replies)
        if isinstance(reply, Exception):
            raise reply
        return reply

    cache = make_cache(workspace, render)
    with pytest.raises(ValueError, match="broken graph"):
        cache.current_page(30)
    assert cache.current_page(30) == b"fine"


def test_the_browser_gets_a_page_that_reloads_itself_while_studio_prepares(workspace, monkeypatch):
    """DEV-341 AC-2"""
    root, store = workspace
    release = threading.Event()
    server = run_studio_server(store, root, port=0)
    server.page_cache._render = lambda: release.wait(30) and "<html>studio</html>"
    monkeypatch.setattr(server.page_cache, "current_page", lambda: StudioPageCache.current_page(server.page_cache, 0.01))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{server.server_address[1]}/"
        with urllib.request.urlopen(url) as reply:
            body = reply.read().decode("utf-8")
            assert reply.status == 202 and "Preparing Studio" in body and "location.reload()" in body
        release.set()
        assert server.page_cache._built.wait(30)
        with urllib.request.urlopen(url) as reply:
            assert reply.status == 200 and reply.read() == b"<html>studio</html>"
    finally:
        release.set()
        server.shutdown()
        server.server_close()
