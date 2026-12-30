"""Offline installs make no implicit network request; partial or failed ingestion is never complete (DEV-274 AC-4)."""

import socket
import zipfile

import pytest

from agtoosa.cli.main import main
from agtoosa.parser.multimodal import office_reader as orr
from agtoosa.parser.multimodal.office_reader import read_content


@pytest.fixture
def no_network(monkeypatch):
    attempts = []

    def deny(*a, **k):
        attempts.append(a)
        raise AssertionError("network access attempted")

    monkeypatch.setattr(socket.socket, "connect", deny)
    monkeypatch.setattr(socket, "create_connection", deny)
    monkeypatch.setattr(socket, "getaddrinfo", deny)
    return attempts


def _docx(path, text="hello"):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml",
                   '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                   f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>")


def test_full_offline_workflow_makes_no_network_request(tmp_path, no_network, capsys):
    (tmp_path / "a.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    (tmp_path / "notes.md").write_text("# T\ntext\n", encoding="utf-8")
    _docx(tmp_path / "d.docx")
    for name in ("x.pdf", "x.png", "x.wav", "x.mp4"):
        (tmp_path / name).write_bytes(b"x")
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    for f in ("notes.md", "d.docx", "x.pdf", "x.png", "x.wav", "x.mp4"):
        main(["-C", str(tmp_path), "content", f])
    main(["-C", str(tmp_path), "investigate", "where is f"])
    main(["-C", str(tmp_path), "ledger"])
    assert no_network == []


@pytest.mark.parametrize("name,payload", [("bad.docx", b"not a zip"), ("missing.pdf", None), ("x.mp4", b"x"), ("x.xyz", b"x")])
def test_failed_or_unsupported_reads_are_never_complete(tmp_path, name, payload):
    f = tmp_path / name
    if payload is not None:
        f.write_bytes(payload)
    res = read_content(f)
    assert not res.complete and res.status in ("error", "unsupported")
    assert main(["-C", str(tmp_path), "content", name]) == 1


def test_truncated_read_is_partial_not_complete(tmp_path, monkeypatch):
    monkeypatch.setattr(orr, "MAX_SECTIONS", 2)
    f = tmp_path / "big.md"
    f.write_text("\n".join(f"# H{i}\nbody" for i in range(6)), encoding="utf-8")
    res = read_content(f)
    assert res.status == "partial" and not res.complete and len(res.sections) == 2
    assert main(["-C", str(tmp_path), "content", "big.md"]) == 1


def test_oversized_archive_is_error(tmp_path, monkeypatch):
    monkeypatch.setattr(orr, "MAX_ARCHIVE_BYTES", 10)
    _docx(tmp_path / "d.docx")
    assert read_content(tmp_path / "d.docx").status == "error"
