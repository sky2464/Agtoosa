"""DEV-067: cited content readers, unsupported diagnostics and limits."""

import zipfile
from pathlib import Path

from agtoosa.parser.multimodal import office_reader as orr

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
A = 'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"'
S = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def _zip(path: Path, parts: dict) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for k, v in parts.items():
            zf.writestr(k, v)
    return path


def test_markdown_sections_have_stable_distinct_ids_and_line_citations(tmp_path):
    p = tmp_path / "d.md"
    p.write_text("# Title\nintro\n## Usage\nfirst\n## Usage\nsecond\n```\n# not a heading\n```\n", encoding="utf-8")
    res = orr.read_content(p, "d.md")
    assert res.complete
    ids = [s.section_id for s in res.sections]
    assert len(ids) == len(set(ids)) == 3 and ids[2].endswith("usage-2")
    usage = res.sections[1]
    assert usage.text == "first" and usage.citation == "d.md:3-4"
    assert "# not a heading" in res.sections[2].text


def test_docx_paragraph_citations(tmp_path):
    body = f'<w:document {W}><w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p><w:p/><w:p><w:r><w:t>World</w:t></w:r></w:p></w:body></w:document>'
    res = orr.read_content(_zip(tmp_path / "a.docx", {"word/document.xml": body}))
    assert res.complete and [s.text for s in res.sections] == ["Hello", "World"]
    assert res.sections[1].citation.endswith("#paragraph=2")


def test_pptx_slide_citations_in_numeric_order(tmp_path):
    def slide(t): return f'<sld {A}><a:p><a:r><a:t>{t}</a:t></a:r></a:p></sld>'
    parts = {"ppt/slides/slide10.xml": slide("ten"), "ppt/slides/slide2.xml": slide("two")}
    res = orr.read_content(_zip(tmp_path / "a.pptx", parts))
    assert [s.citation.split("#")[1] for s in res.sections] == ["slide=2", "slide=10"]


def test_xlsx_cells_with_shared_strings(tmp_path):
    parts = {
        "xl/workbook.xml": f'<workbook {S}><sheets><sheet name="Data" sheetId="1"/></sheets></workbook>',
        "xl/sharedStrings.xml": f'<sst {S}><si><t>Name</t></si><si><t>Ada</t></si></sst>',
        "xl/worksheets/sheet1.xml": f'<worksheet {S}><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1"><v>7</v></c></row>'
                                    f'<row r="2"><c r="A2" t="s"><v>1</v></c></row></sheetData></worksheet>',
    }
    res = orr.read_content(_zip(tmp_path / "a.xlsx", parts))
    assert res.complete and res.sections[0].text == "A1=Name | B1=7"
    assert res.sections[1].citation.endswith("#sheet=Data&cell=A2")


def test_unsupported_error_and_limits_are_explicit_never_empty_success(tmp_path, monkeypatch):
    from agtoosa.parser.multimodal import optional_adapters
    monkeypatch.setattr(optional_adapters, "_importable", lambda m: False)
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4")
    r = orr.read_content(pdf)
    assert r.status == "unsupported" and not r.complete and r.diagnostics
    bad = tmp_path / "bad.docx"
    bad.write_bytes(b"not a zip")
    assert orr.read_content(bad).status == "error"
    assert orr.read_content(tmp_path / "missing.md").status == "error"
    evil = _zip(tmp_path / "evil.docx", {"word/document.xml": '<!DOCTYPE x [<!ENTITY a "b">]><w:document ' + W + '/>'})
    r = orr.read_content(evil)
    assert r.status == "error" and "DOCTYPE" in r.diagnostics[0]
    empty = _zip(tmp_path / "empty.docx", {"word/document.xml": f'<w:document {W}><w:body/></w:document>'})
    r = orr.read_content(empty)
    assert r.diagnostics == ["no text content found"]


def test_audio_without_a_cached_model_is_unsupported_and_never_downloads(tmp_path, monkeypatch):
    import sys
    import types

    from agtoosa.parser.multimodal import optional_adapters
    from agtoosa.parser.multimodal.office_reader import read_content

    seen = {}

    class UncachedModel:
        def __init__(self, *args, **kwargs):
            seen.update(kwargs)
            raise OSError("model not found in local cache")

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=UncachedModel))
    monkeypatch.setattr(optional_adapters, "_importable", lambda m: True)
    (tmp_path / "x.wav").write_bytes(b"x")
    res = read_content(tmp_path / "x.wav")
    assert seen["local_files_only"] is True
    assert res.status == "unsupported" and not res.complete
    assert "not cached" in res.diagnostics[0]
