"""URL, redirect, path and size validation (DEV-274 AC-3)."""

import pytest

from agtoosa.parser.multimodal import url_fetch as uf
from agtoosa.parser.multimodal.doc_ingester import DocumentIngester


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x.org/a", "http://user:pw@x.org/", "http://localhost/a",
                                 "http://127.0.0.1/", "http://169.254.169.254/latest", "http://10.0.0.5/", "https:///nohost"])
def test_unsafe_urls_refused_without_calling_opener(url):
    called = []
    out = uf.fetch_url(url, opener=lambda u, n: called.append(u) or (200, None, b"x"))
    assert out.status == uf.ERROR and called == []


def test_fetched_body_is_distinct_from_metadata_and_error_placeholder():
    ing = DocumentIngester()
    ok = ing.ingest_url("https://example.org/a", opener=lambda u, n: (200, None, b"<title>Spec</title>body"))[0][0]
    assert ok.name == "Spec" and ok.metadata["content_status"] == "fetched" and ok.metadata["complete"] is True
    meta = ing.ingest_url("https://example.org/a", fetch=False)[0][0]
    assert meta.metadata["content_status"] == "metadata_only" and meta.metadata["complete"] is False
    err = ing.ingest_url("https://example.org/a", opener=lambda u, n: (404, None, b""))[0][0]
    assert err.metadata["content_status"] == "error" and err.metadata["complete"] is False and "404" in err.metadata["error"]


def test_redirect_to_unsafe_target_is_refused_and_chain_is_bounded():
    out = uf.fetch_url("https://example.org/a", opener=lambda u, n: (302, "http://127.0.0.1/admin", b""))
    assert out.status == uf.ERROR and "refused" in out.diagnostics[0]
    loop = uf.fetch_url("https://example.org/a", opener=lambda u, n: (302, "/b", b""))
    assert loop.status == uf.ERROR and "redirects" in loop.diagnostics[0]
    good = uf.fetch_url("https://example.org/a", opener=lambda u, n: (302, "/b", b"") if u.endswith("/a") else (200, None, b"ok"))
    assert good.status == uf.FETCHED and good.final_url == "https://example.org/b"


def test_oversize_body_is_truncated_and_not_complete():
    out = uf.fetch_url("https://example.org/a", opener=lambda u, n: (200, None, b"x" * (n + 1)), max_bytes=100)
    assert out.status == uf.FETCHED and out.truncated and not out.complete and len(out.body) == 100


def test_network_exception_becomes_error():
    def boom(u, n):
        raise OSError("down")
    assert uf.fetch_url("https://example.org/a", opener=boom).status == uf.ERROR


def test_ingest_refuses_path_outside_workspace(tmp_path):
    import json
    from agtoosa.cli.main import main
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "secret.md"
    outside.write_text("# s\n", encoding="utf-8")
    assert main(["-C", str(ws), "ingest", str(outside)]) == 1
