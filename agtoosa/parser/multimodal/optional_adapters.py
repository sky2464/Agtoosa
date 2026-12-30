"""Optional content adapters (PDF, image OCR, audio) with truthful availability (DEV-067).

Each adapter needs a third-party package that is NOT a core dependency. Install the
matching extra (``agtoosa[pdf]``, ``agtoosa[ocr]``, ``agtoosa[audio]``). When the package
is missing the reader returns an explicit ``unsupported`` result naming the extra, and
``adapter_status`` reports what is actually importable right now, never a static claim.
"""

from __future__ import annotations

import importlib
import importlib.util
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from agtoosa.core import install_source

MAX_PDF_PAGES = 2000
PDF_LIMITS = ("PDF limits: text layer only (no OCR, layout, tables or images); "
              f"at most {MAX_PDF_PAGES} pages; encrypted files are not decrypted")

# Provenance of each adapter's engine; recorded with every derived result.
ENGINES = {"ocr": ("local", "tesseract", "1"), "audio": ("local", "faster-whisper-tiny", "1"),
           "video": ("local", "ffmpeg+faster-whisper-tiny", "1")}

# DEV-321: media files above this size are refused before any decoding.
MAX_MEDIA_BYTES = 2 * 1024 ** 3
MEDIA_LIMIT_MESSAGE = "media file exceeds the 2 GB limit (MAX_MEDIA_BYTES); not decoded"
FFMPEG_TIMEOUT_S = 600


@dataclass(frozen=True)
class AdapterSpec:
    name: str
    extra: str
    modules: tuple[str, ...]
    extensions: tuple[str, ...]
    binaries: tuple[str, ...] = ()


ADAPTERS = (
    AdapterSpec("pdf", "pdf", ("pypdf",), (".pdf",)),
    AdapterSpec("ocr", "ocr", ("PIL", "pytesseract"), (".png", ".jpg", ".jpeg")),
    AdapterSpec("audio", "audio", ("faster_whisper",), (".mp3", ".wav", ".m4a", ".flac", ".ogg")),
    AdapterSpec("video", "audio", ("faster_whisper",), (".mp4", ".mov", ".webm", ".mkv"), ("ffmpeg",)),
)


def _importable(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def adapter_for(ext: str) -> AdapterSpec | None:
    return next((a for a in ADAPTERS if ext in a.extensions), None)


def _binary(name: str) -> str | None:
    return shutil.which(name)


def adapter_available(spec: AdapterSpec) -> bool:
    return all(_importable(m) for m in spec.modules) and all(_binary(b) for b in spec.binaries)


def adapter_status() -> list[dict]:
    """Report each optional adapter as installed or missing, measured at call time."""
    out = []
    for a in ADAPTERS:
        have = adapter_available(a)
        out.append({"adapter": a.name, "installed": have, "extensions": list(a.extensions),
                    "install_hint": "" if have else install_source.install_hint(a.extra)})
    return out


def missing_message(spec: AdapterSpec) -> str:
    missing_bins = [b for b in spec.binaries if not _binary(b)]
    missing_mods = [m for m in spec.modules if not _importable(m)]
    parts = []
    if missing_mods or not missing_bins:
        parts.append(f"run: {install_source.install_hint(spec.extra)}")
    if missing_bins:
        parts.append("install " + ", ".join(missing_bins) + " on PATH")
    return f"{spec.name} adapter not installed; " + "; ".join(parts)


def _too_large(path: Path) -> bool:
    try:
        return path.stat().st_size > MAX_MEDIA_BYTES
    except OSError:
        return False


def read_pdf(path: Path, shown: str, make_result: Callable, make_section: Callable):
    pypdf = importlib.import_module("pypdf")
    reader = pypdf.PdfReader(str(path))
    if getattr(reader, "is_encrypted", False):
        return make_result(shown, "pdf", "error", [], ["PDF is encrypted; not decrypted"])
    sections, diags, status = [], [], "complete"
    for n, page in enumerate(reader.pages, 1):
        if n > MAX_PDF_PAGES:
            status = "partial"
            diags.append(f"truncated at {MAX_PDF_PAGES} pages")
            break
        text = (page.extract_text() or "").strip()
        if not text:
            diags.append(f"page {n} has no extractable text (scanned image? OCR is not applied to PDFs)")
            status = "partial"
            continue
        sections.append(make_section(f"page:{shown}:{n}", f"Page {n}", text, f"{shown}#page={n}"))
    if not sections and status == "complete":
        status = "partial"
    diags.append(PDF_LIMITS)
    return make_result(shown, "pdf", status, sections, diags)


def read_image(path: Path, shown: str, make_result: Callable, make_section: Callable):
    from PIL import Image  # noqa: PLC0415
    import pytesseract  # noqa: PLC0415

    try:
        img = Image.open(path)
        width, height = img.size
        text = pytesseract.image_to_string(img).strip()
    except pytesseract.TesseractNotFoundError:
        return make_result(shown, path.suffix.lstrip("."), "unsupported", [],
                           ["pytesseract is installed but the tesseract binary is not on PATH"])
    if not text:
        return make_result(shown, path.suffix.lstrip("."), "partial", [], ["OCR found no text"])
    return make_result(shown, path.suffix.lstrip("."), "complete",
                       [make_section(f"image:{shown}", path.name, text, f"{shown}#region=0,0,{width},{height}")], ["text is OCR output; may contain errors"])


def read_audio(path: Path, shown: str, make_result: Callable, make_section: Callable):
    if _too_large(path):
        return make_result(shown, path.suffix.lstrip("."), "unsupported", [], [MEDIA_LIMIT_MESSAGE])
    from faster_whisper import WhisperModel  # noqa: PLC0415

    try:
        # Never download weights implicitly: an install without a cached model must stay offline.
        model = WhisperModel("tiny", device="cpu", compute_type="int8", local_files_only=True)
    except Exception:  # noqa: BLE001 - the cache-miss error type belongs to huggingface_hub
        return make_result(shown, path.suffix.lstrip("."), "unsupported", [],
                           ["faster-whisper is installed but the 'tiny' model is not cached locally; "
                            "download it once with faster_whisper.download_model('tiny')"])
    segments, _info = model.transcribe(str(path))
    sections = [make_section(f"audio:{shown}:{i}", f"{s.start:.1f}s-{s.end:.1f}s", s.text.strip(),
                             f"{shown}#t={s.start:.1f}-{s.end:.1f}")
                for i, s in enumerate(segments, 1) if s.text.strip()]
    return make_result(shown, path.suffix.lstrip("."), "complete" if sections else "partial", sections,
                       ["text is machine transcription; may contain errors"])


def ffmpeg_audio_args(ffmpeg: str, src: Path, dst: Path) -> list[str]:
    """Fixed argument list (no shell): mono 16 kHz WAV of the audio track, video dropped."""
    return [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(src),
            "-vn", "-ac", "1", "-ar", "16000", "-f", "wav", str(dst)]


def read_video(path: Path, shown: str, make_result: Callable, make_section: Callable):
    """Video: extract the audio track with local ffmpeg, then transcribe it with ``read_audio`` (DEV-321)."""
    fmt = path.suffix.lstrip(".")
    if _too_large(path):
        return make_result(shown, fmt, "unsupported", [], [MEDIA_LIMIT_MESSAGE])
    ffmpeg = _binary("ffmpeg")
    if not ffmpeg:
        return make_result(shown, fmt, "unsupported", [], ["video adapter needs the ffmpeg binary on PATH"])
    with tempfile.TemporaryDirectory(prefix="agtoosa-video-") as tmp:
        wav = Path(tmp) / "audio.wav"
        try:
            proc = subprocess.run(ffmpeg_audio_args(ffmpeg, path, wav), shell=False, capture_output=True,
                                  timeout=FFMPEG_TIMEOUT_S, check=False)
        except subprocess.TimeoutExpired:
            return make_result(shown, fmt, "error", [], [f"ffmpeg timed out after {FFMPEG_TIMEOUT_S}s"])
        if proc.returncode != 0 or not wav.exists():
            err = (proc.stderr or b"").decode("utf-8", "replace").strip()[:200]
            return make_result(shown, fmt, "error", [], [f"ffmpeg failed ({proc.returncode}): {err}"])
        res = read_audio(wav, shown, make_result, make_section)
    res.fmt = fmt
    res.diagnostics.append("audio track extracted with local ffmpeg")
    return res


READERS = {"pdf": read_pdf, "ocr": read_image, "audio": read_audio, "video": read_video}
