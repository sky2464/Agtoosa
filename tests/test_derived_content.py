"""PDF limits, derived-content provenance, content-hash cache and egress (DEV-274 AC-1, AC-2, AC-4)."""

import sys
import types

import pytest

from agtoosa.parser.multimodal import derived, optional_adapters as oa
from agtoosa.parser.multimodal.office_reader import read_content
from agtoosa.semantic.gateway import SemanticProviderConfig


class _Page:
    def __init__(self, t):
        self._t = t

    def extract_text(self):
        return self._t


def _fake_pypdf(monkeypatch, pages):
    mod = types.SimpleNamespace(PdfReader=lambda p: types.SimpleNamespace(is_encrypted=False, pages=[_Page(t) for t in pages]))
    monkeypatch.setitem(sys.modules, "pypdf", mod)
    monkeypatch.setattr(oa, "_importable", lambda m: True)


def test_pdf_pages_cited_and_limits_stated(tmp_path, monkeypatch):
    _fake_pypdf(monkeypatch, ["alpha", "beta"])
    f = tmp_path / "d.pdf"
    f.write_bytes(b"%PDF")
    res = read_content(f, "d.pdf")
    assert [s.citation for s in res.sections] == ["d.pdf#page=1", "d.pdf#page=2"]
    assert res.status == "complete" and any(d.startswith("PDF limits") for d in res.diagnostics)


def test_pdf_without_dependency_is_unsupported(tmp_path, monkeypatch):
    monkeypatch.setattr(oa, "_importable", lambda m: False)
    f = tmp_path / "d.pdf"
    f.write_bytes(b"%PDF")
    assert read_content(f).status == "unsupported"


def _fake_audio(monkeypatch, calls):
    def reader(path, shown, make_result, make_section):
        calls.append(shown)
        return make_result(shown, "wav", "complete", [make_section("a:1", "0.0s-1.0s", "hi", f"{shown}#t=0.0-1.0")], [])
    monkeypatch.setattr(oa, "_importable", lambda m: True)
    monkeypatch.setitem(oa.READERS, "audio", reader)


def test_cache_keyed_by_content_and_engine_and_records_provenance(tmp_path, monkeypatch):
    calls = []
    _fake_audio(monkeypatch, calls)
    f = tmp_path / "a.wav"
    f.write_bytes(b"one")
    cache = tmp_path / "cache"
    r1 = read_content(f, "a.wav", cache_dir=cache)
    assert any(d.startswith("provenance: audio/local/faster-whisper-tiny/p1") for d in r1.diagnostics)
    r2 = read_content(f, "a.wav", cache_dir=cache)
    assert len(calls) == 1 and "served from content-hash cache" in r2.diagnostics
    assert r2.sections[0].citation == "a.wav#t=0.0-1.0"
    read_content(f, "a.wav", cache_dir=cache, engines={"audio": ("local", "faster-whisper-tiny", "2")})  # prompt version
    f.write_bytes(b"two")
    read_content(f, "a.wav", cache_dir=cache)  # content changed
    assert len(calls) == 3


def test_cloud_provider_blocked_without_gateway_opt_in(tmp_path, monkeypatch):
    calls = []
    _fake_audio(monkeypatch, calls)
    f = tmp_path / "a.wav"
    f.write_bytes(b"x")
    eng = {"audio": ("anthropic", "m", "1")}
    res = read_content(f, "a.wav", engines=eng)
    assert res.status == "error" and "egress" in res.diagnostics[0] and calls == []
    cfg = SemanticProviderConfig(provider_name="anthropic", allow_cloud_egress=True)
    assert read_content(f, "a.wav", engines=eng, gateway_config=cfg).status == "complete"


def test_cache_key_changes_with_each_input():
    base = derived.Provenance("ocr", "local", "m", "1")
    keys = {derived.cache_key(b"x", base), derived.cache_key(b"y", base),
            derived.cache_key(b"x", derived.Provenance("ocr", "p2", "m", "1")),
            derived.cache_key(b"x", derived.Provenance("ocr", "local", "m2", "1")),
            derived.cache_key(b"x", derived.Provenance("ocr", "local", "m", "2")),
            derived.cache_key(b"x", derived.Provenance("audio", "local", "m", "1"))}
    assert len(keys) == 6
