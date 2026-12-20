"""Optional content adapters (PDF, image OCR, audio) with truthful availability (DEV-067).

Each adapter needs a third-party package that is NOT a core dependency. Install the
matching extra (``agtoosa[pdf]``, ``agtoosa[ocr]``, ``agtoosa[audio]``). When the package
is missing the reader returns an explicit ``unsupported`` result naming the extra, and
``adapter_status`` reports what is actually importable right now, never a static claim.
"""

from __future__ import annotations

import importlib
import importlib.util
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

MAX_PDF_PAGES = 2000
PDF_LIMITS = ("PDF limits: text layer only (no OCR, layout, tables or images); "
              f"at most {MAX_PDF_PAGES} pages; encrypted files are not decrypted")

# Provenance of each adapter's engine; recorded with every derived result.
ENGINES = {"ocr": ("local", "tesseract", "1"), "audio": ("local", "faster-whisper-tiny", "1")}


@dataclass(frozen=True)
class AdapterSpec:
    name: str
    extra: str
    modules: tuple[str, ...]
    extensions: tuple[str, ...]


ADAPTERS = (
    AdapterSpec("pdf", "pdf", ("pypdf",), (".pdf",)),
    AdapterSpec("ocr", "ocr", ("PIL", "pytesseract"), (".png", ".jpg", ".jpeg")),
    AdapterSpec("audio", "audio", ("faster_whisper",), (".mp3", ".wav")),
)


def _importable(module: str) -> bool:
    try:
        return importlib.util.find_spec(module) is not None
    except (ImportError, ValueError):
        return False


def adapter_for(ext: str) -> AdapterSpec | None:
    return next((a for a in ADAPTERS if ext in a.extensions), None)


def adapter_available(spec: AdapterSpec) -> bool:
    return all(_importable(m) for m in spec.modules)


def adapter_status() -> list[dict]:
    """Report each optional adapter as installed or missing, measured at call time."""
    out = []
    for a in ADAPTERS:
        have = adapter_available(a)
        out.append({"adapter": a.name, "installed": have, "extensions": list(a.extensions),
                    "install_hint": "" if have else f"pip install 'agtoosa[{a.extra}]'"})
    return out


def missing_message(spec: AdapterSpec) -> str:
    return f"{spec.name} adapter not installed; run: pip install 'agtoosa[{spec.extra}]'"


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


READERS = {"pdf": read_pdf, "ocr": read_image, "audio": read_audio}
