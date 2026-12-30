"""DEV-321 Task 2.1: video and wider audio formats through optional local adapters."""

import sys
import types
from pathlib import Path

import pytest

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core import install_source
from agtoosa.parser.multimodal import optional_adapters as oa
from agtoosa.parser.multimodal.office_reader import read_content


class _Seg:
    def __init__(self, start, end, text):
        self.start, self.end, self.text = start, end, text


def _fake_whisper(monkeypatch, segments=None):
    mod = types.ModuleType("faster_whisper")

    class WhisperModel:
        def __init__(self, *a, **k):
            assert k.get("local_files_only") is True

        def transcribe(self, path):
            assert Path(path).exists()
            return iter(segments or [_Seg(0.0, 1.5, "hello world"), _Seg(1.5, 3.0, "second line")]), None

    mod.WhisperModel = WhisperModel
    monkeypatch.setitem(sys.modules, "faster_whisper", mod)
    monkeypatch.setattr(oa, "_importable", lambda m: True)


def test_ac2_status_lists_new_audio_extensions():
    """DEV-321 AC-2"""
    audio = next(a for a in oa.adapter_status() if a["adapter"] == "audio")
    for ext in (".m4a", ".flac", ".ogg"):
        assert ext in audio["extensions"]
    video = next(a for a in oa.adapter_status() if a["adapter"] == "video")
    assert set(video["extensions"]) == {".mp4", ".mov", ".webm", ".mkv"}


@pytest.mark.parametrize("ext", [".m4a", ".flac", ".ogg"])
def test_ac2_new_audio_formats_transcribe(tmp_path, monkeypatch, ext):
    """DEV-321 AC-2"""
    _fake_whisper(monkeypatch)
    f = tmp_path / f"clip{ext}"
    f.write_bytes(b"\x00" * 16)
    res = read_content(f, f.name)
    assert res.status == "complete"
    assert res.sections[0].citation == f"{f.name}#t=0.0-1.5"


@pytest.mark.parametrize("ext", [".mp4", ".mov", ".webm", ".mkv"])
def test_ac1_video_with_ffmpeg_gives_timestamped_sections(tmp_path, monkeypatch, ext):
    """DEV-321 AC-1: ffmpeg present."""
    _fake_whisper(monkeypatch)
    monkeypatch.setattr(oa, "_binary", lambda name: "/usr/bin/ffmpeg")
    calls = []

    def fake_run(args, **kw):
        calls.append((args, kw))
        Path(args[-1]).write_bytes(b"RIFF")
        return types.SimpleNamespace(returncode=0, stderr=b"")

    monkeypatch.setattr(oa.subprocess, "run", fake_run)
    f = tmp_path / f"talk{ext}"
    f.write_bytes(b"\x00" * 16)
    res = read_content(f, f.name)
    assert res.status == "complete" and res.fmt == ext.lstrip(".")
    assert all("#t=" in s.citation for s in res.sections)
    args, kw = calls[0]
    assert isinstance(args, list) and kw["shell"] is False and "-vn" in args
    assert any("provenance: video/local/" in d for d in res.diagnostics)


def test_ac1_video_without_ffmpeg_is_unsupported_naming_it(tmp_path, monkeypatch):
    """DEV-321 AC-1: ffmpeg absent."""
    monkeypatch.setattr(oa, "_importable", lambda m: True)
    monkeypatch.setattr(oa, "_binary", lambda name: None)
    f = tmp_path / "talk.mp4"
    f.write_bytes(b"\x00")
    res = read_content(f)
    assert res.status == "unsupported" and "ffmpeg" in res.diagnostics[0]


def test_ac1_video_without_audio_extra_names_the_extra(tmp_path, monkeypatch):
    """DEV-321 AC-1: audio extra absent."""
    monkeypatch.setattr(oa, "_importable", lambda m: False)
    monkeypatch.setattr(oa, "_binary", lambda name: "/usr/bin/ffmpeg")
    f = tmp_path / "talk.mkv"
    f.write_bytes(b"\x00")
    res = read_content(f)
    assert res.status == "unsupported" and install_source.install_hint("audio") in res.diagnostics[0]


def test_ffmpeg_failure_is_an_error_result(tmp_path, monkeypatch):
    _fake_whisper(monkeypatch)
    monkeypatch.setattr(oa, "_binary", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(oa.subprocess, "run",
                        lambda args, **kw: types.SimpleNamespace(returncode=1, stderr=b"bad input"))
    f = tmp_path / "x.webm"
    f.write_bytes(b"\x00")
    res = read_content(f)
    assert res.status == "error" and "ffmpeg failed" in res.diagnostics[0]


@pytest.mark.parametrize("name", ["huge.mp4", "huge.flac"])
def test_ac5_over_2gb_is_unsupported_naming_limit(tmp_path, monkeypatch, name):
    """DEV-321 AC-5"""
    _fake_whisper(monkeypatch)
    monkeypatch.setattr(oa, "_binary", lambda n: "/usr/bin/ffmpeg")
    monkeypatch.setattr(oa, "MAX_MEDIA_BYTES", 8)
    f = tmp_path / name
    f.write_bytes(b"\x00" * 16)
    res = read_content(f)
    assert res.status == "unsupported" and "2 GB" in res.diagnostics[0]


def test_ac5_core_dependencies_stay_empty():
    """DEV-321 AC-5"""
    import tomllib
    data = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8"))
    assert data["project"]["dependencies"] == []
