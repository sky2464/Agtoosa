"""Content-bearing readers with source-bound citations (DEV-067).

Reads Markdown/text sections and OOXML files (.docx, .xlsx, .pptx) using only the
standard library. Every returned section carries a citation (path plus line, paragraph,
sheet/cell or slide). Formats that need optional tooling (PDF, images, audio, video)
return an explicit ``unsupported`` result instead of empty success. A partial read is
reported as ``partial`` and must not count as complete ingestion.
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from xml.etree import ElementTree as ET

from agtoosa.parser.multimodal import derived, optional_adapters

MAX_ARCHIVE_BYTES = 50 * 1024 * 1024   # uncompressed size limit across entries
MAX_MEMBER_BYTES = 10 * 1024 * 1024
MAX_SECTIONS = 5000

UNSUPPORTED = {
    ".pdf": "PDF text extraction needs the optional pdf adapter: pip install 'agtoosa[pdf]'",
    ".png": "image OCR needs an optional adapter that is not installed",
    ".jpg": "image OCR needs an optional adapter that is not installed",
    ".jpeg": "image OCR needs an optional adapter that is not installed",
    ".mp3": "audio transcription needs an optional adapter that is not installed",
    ".wav": "audio transcription needs an optional adapter that is not installed",
    ".mp4": "video transcription needs an optional adapter that is not installed",
}

_NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
}


@dataclass
class ContentSection:
    section_id: str
    title: str
    text: str
    citation: str


@dataclass
class ContentResult:
    path: str
    fmt: str
    status: str  # complete | partial | unsupported | error
    sections: list[ContentSection] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self.status == "complete"


def _to_payload(res: "ContentResult") -> dict:
    return {"fmt": res.fmt, "status": res.status, "diagnostics": res.diagnostics,
            "sections": [s.__dict__ for s in res.sections]}


def read_content(path: Path, display: str | None = None, cache_dir: Path | None = None,
                 gateway_config=None, engines: dict | None = None) -> ContentResult:
    """Read one file into cited sections, or say precisely why it cannot be read.

    OCR and transcription results are cached by content hash plus adapter, provider,
    model and prompt version, and carry that provenance in their diagnostics.
    """
    shown = display or str(path)
    ext = path.suffix.lower()
    spec = optional_adapters.adapter_for(ext)
    if spec is not None and path.is_file():
        if not optional_adapters.adapter_available(spec):
            return ContentResult(shown, ext.lstrip("."), "unsupported", diagnostics=[optional_adapters.missing_message(spec)])
        prov = None
        if spec.name in optional_adapters.ENGINES or (engines and spec.name in engines):
            provider, model, pv = (engines or {}).get(spec.name) or optional_adapters.ENGINES[spec.name]
            prov = derived.Provenance(spec.name, provider, model, pv)
            try:
                derived.check_egress(prov, gateway_config)
            except Exception as exc:
                return ContentResult(shown, ext.lstrip("."), "error", diagnostics=[f"{type(exc).__name__}: {exc}"])
            if cache_dir is not None:
                key = derived.cache_key(path.read_bytes(), prov)
                hit = derived.DerivedCache(cache_dir).fetch_derived(key)
                if hit:
                    res = ContentResult(shown, hit["fmt"], hit["status"], [ContentSection(**s) for s in hit["sections"]],
                                        hit["diagnostics"] + ["served from content-hash cache"])
                    return res
        try:
            res = optional_adapters.READERS[spec.name](path, shown, _make_result, ContentSection)
            if prov is not None:
                res.diagnostics.append(f"provenance: {prov.label()}")
                if cache_dir is not None and res.status in ("complete", "partial"):
                    derived.DerivedCache(cache_dir).store_derived(key, _to_payload(res))
            return res
        except Exception as exc:  # third-party parsers raise many types; report, never crash
            return ContentResult(shown, ext.lstrip("."), "error", diagnostics=[f"{spec.name} adapter failed: {type(exc).__name__}: {exc}"])
    if ext in UNSUPPORTED:
        return ContentResult(shown, ext.lstrip("."), "unsupported", diagnostics=[UNSUPPORTED[ext]])
    if not path.is_file():
        return ContentResult(shown, ext.lstrip("."), "error", diagnostics=["file not found"])
    try:
        if ext in (".md", ".markdown", ".txt", ".rst"):
            return _read_text(path, shown)
        if ext in (".docx", ".xlsx", ".pptx"):
            return _read_ooxml(path, shown, ext)
    except (zipfile.BadZipFile, ET.ParseError, OSError, ValueError, KeyError) as exc:
        return ContentResult(shown, ext.lstrip("."), "error", diagnostics=[f"{type(exc).__name__}: {exc}"])
    return ContentResult(shown, ext.lstrip("."), "unsupported", diagnostics=[f"no reader for {ext or 'this file type'}"])


def _make_result(shown: str, fmt: str, status: str, sections: list, diagnostics: list) -> ContentResult:
    return ContentResult(shown, fmt, status, list(sections), list(diagnostics))


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "section"


def _read_text(path: Path, shown: str) -> ContentResult:
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    heading = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")
    result = ContentResult(shown, path.suffix.lstrip(".") or "txt", "complete")
    seen: dict[str, int] = {}
    in_fence = False
    cur_title, cur_start, buf = path.stem, 1, []

    def flush(end: int) -> None:
        text = "\n".join(buf).strip()
        if not text and cur_start == 1:
            return
        base = _slug(cur_title)
        seen[base] = seen.get(base, 0) + 1
        sid = base if seen[base] == 1 else f"{base}-{seen[base]}"  # repeated headings stay distinct
        result.sections.append(ContentSection(f"section:{shown}:{sid}", cur_title, text, f"{shown}:{cur_start}-{end}"))

    for i, line in enumerate(lines, 1):
        if line.strip().startswith("```"):
            in_fence = not in_fence
        m = None if in_fence else heading.match(line)
        if m:
            flush(i - 1)
            cur_title, cur_start, buf = m.group(2), i, []
        else:
            buf.append(line)
    flush(len(lines))
    if len(result.sections) > MAX_SECTIONS:
        result.sections = result.sections[:MAX_SECTIONS]
        result.status = "partial"
        result.diagnostics.append(f"truncated at {MAX_SECTIONS} sections")
    return result


def _member(zf: zipfile.ZipFile, name: str) -> ET.Element:
    info = zf.getinfo(name)
    if info.file_size > MAX_MEMBER_BYTES:
        raise ValueError(f"{name} exceeds the {MAX_MEMBER_BYTES} byte member limit")
    data = zf.read(name)
    if b"<!DOCTYPE" in data[:2048] or b"<!ENTITY" in data[:4096]:
        raise ValueError(f"{name} declares a DOCTYPE/entity; refusing to parse")
    return ET.fromstring(data)


def _read_ooxml(path: Path, shown: str, ext: str) -> ContentResult:
    fmt = ext.lstrip(".")
    result = ContentResult(shown, fmt, "complete")
    with zipfile.ZipFile(path) as zf:
        if sum(i.file_size for i in zf.infolist()) > MAX_ARCHIVE_BYTES:
            return ContentResult(shown, fmt, "error", diagnostics=["archive exceeds the uncompressed size limit"])
        if ext == ".docx":
            root = _member(zf, "word/document.xml")
            n = 0
            for p in root.iter(f"{{{_NS['w']}}}p"):
                text = "".join(t.text or "" for t in p.iter(f"{{{_NS['w']}}}t")).strip()
                if not text:
                    continue
                n += 1
                result.sections.append(ContentSection(f"para:{shown}:{n}", f"Paragraph {n}", text, f"{shown}#paragraph={n}"))
        elif ext == ".pptx":
            slides = sorted((n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)),
                            key=lambda n: int(re.findall(r"\d+", n)[-1]))
            for name in slides:
                num = int(re.findall(r"\d+", name)[-1])
                root = _member(zf, name)
                text = "\n".join("".join(t.text or "" for t in p.iter(f"{{{_NS['a']}}}t")).strip()
                                 for p in root.iter(f"{{{_NS['a']}}}p")).strip()
                if text:
                    result.sections.append(ContentSection(f"slide:{shown}:{num}", f"Slide {num}", text, f"{shown}#slide={num}"))
        else:
            _read_xlsx(zf, shown, result)
    if len(result.sections) > MAX_SECTIONS:
        result.sections = result.sections[:MAX_SECTIONS]
        result.status = "partial"
        result.diagnostics.append(f"truncated at {MAX_SECTIONS} sections")
    if not result.sections and result.status == "complete":
        result.diagnostics.append("no text content found")
    return result


def _read_xlsx(zf: zipfile.ZipFile, shown: str, result: ContentResult) -> None:
    shared: list[str] = []
    if "xl/sharedStrings.xml" in zf.namelist():
        for si in _member(zf, "xl/sharedStrings.xml").iter(f"{{{_NS['s']}}}si"):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{_NS['s']}}}t")))
    names: dict[str, str] = {}
    wb = _member(zf, "xl/workbook.xml")
    for idx, sh in enumerate(wb.iter(f"{{{_NS['s']}}}sheet"), 1):
        names[f"xl/worksheets/sheet{idx}.xml"] = sh.get("name", f"Sheet{idx}")
    for member, sheet in names.items():
        if member not in zf.namelist():
            result.status = "partial"
            result.diagnostics.append(f"sheet '{sheet}' has no readable worksheet part")
            continue
        for row in _member(zf, member).iter(f"{{{_NS['s']}}}row"):
            cells = []
            for c in row.iter(f"{{{_NS['s']}}}c"):
                v = c.find(f"{{{_NS['s']}}}v")
                if v is None or v.text is None:
                    continue
                cells.append((c.get("r", "?"), shared[int(v.text)] if c.get("t") == "s" and int(v.text) < len(shared) else v.text))
            if cells:
                first = cells[0][0]
                text = " | ".join(f"{ref}={val}" for ref, val in cells)
                result.sections.append(ContentSection(f"row:{shown}:{sheet}:{first}", f"{sheet} row {row.get('r', '?')}",
                                                      text, f"{shown}#sheet={sheet}&cell={first}"))
