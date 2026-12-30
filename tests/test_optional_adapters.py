"""Optional adapters report truthfully and degrade to explicit diagnostics."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

from agtoosa.core import install_source
from agtoosa.parser.multimodal import optional_adapters as oa
from agtoosa.parser.multimodal.office_reader import read_content

ROOT = Path(__file__).resolve().parents[1]


def _pretend_missing(monkeypatch, name="pdf"):
    monkeypatch.setattr(oa, "_importable", lambda m: False)


def test_missing_adapter_is_unsupported_and_names_extra(tmp_path, monkeypatch):
    _pretend_missing(monkeypatch)
    for ext, extra in ((".pdf", "pdf"), (".png", "ocr"), (".wav", "audio")):
        f = tmp_path / f"a{ext}"
        f.write_bytes(b"x")
        res = read_content(f)
        assert res.status == "unsupported" and not res.complete
        assert install_source.install_hint(extra) in res.diagnostics[0]


def test_status_reflects_actual_importability(monkeypatch):
    monkeypatch.setattr(oa, "_importable", lambda m: m == "pypdf")
    st = {a["adapter"]: a for a in oa.adapter_status()}
    assert st["pdf"]["installed"] and st["pdf"]["install_hint"] == ""
    assert not st["ocr"]["installed"] and st["ocr"]["install_hint"] == install_source.install_hint("ocr")
    assert not st["audio"]["installed"]


def test_adapter_crash_becomes_error_not_exception(tmp_path, monkeypatch):
    monkeypatch.setattr(oa, "_importable", lambda m: True)
    f = tmp_path / "bad.pdf"
    f.write_bytes(b"not a pdf")
    monkeypatch.setitem(oa.READERS, "pdf", lambda *a: (_ for _ in ()).throw(RuntimeError("boom")))
    res = read_content(f)
    assert res.status == "error" and "boom" in res.diagnostics[0]


def test_pdf_with_pypdf_gives_page_citations(tmp_path):
    pytest.importorskip("pypdf")
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(200, 200)
    f = tmp_path / "blank.pdf"
    with open(f, "wb") as fh:
        w.write(fh)
    res = read_content(f)
    assert res.status == "partial" and not res.complete  # blank page has no text: never reported complete
    assert any("no extractable text" in d for d in res.diagnostics)


def test_audio_extra_excludes_incompatible_pyav():
    # faster-whisper passes an argument that PyAV 19 removed, so every transcription failed.
    assert '"av<19"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_extras_declared_in_pyproject():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    for extra in ("pdf", "ocr", "audio", "grammars"):
        assert f"\n{extra} = [" in text


def test_cli_adapters_json():
    out = subprocess.run([sys.executable, "-m", "agtoosa.cli.main", "content", "--adapters", "--json"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert {a["adapter"] for a in json.loads(out)} == {"pdf", "ocr", "audio", "video"}
