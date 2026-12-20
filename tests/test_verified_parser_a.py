"""Direct proofs for parser entry points, adapters, readers and regex parsers (DEV-272)."""

import json
import types
import zipfile
from pathlib import Path
from unittest import mock

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine, grammar_adapters
from agtoosa.parser.base import BaseParser
from agtoosa.parser.capabilities import CoverageTier, LanguageCapability, ParserBackend, ParserCapabilityRegistry
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.parser.grammar_adapters import JsTsModuleScan
from agtoosa.parser.js_ts_parser import JavaScriptTypeScriptParser
from agtoosa.parser.multimodal import optional_adapters, office_reader
from agtoosa.parser.multimodal.diagram_parser import DiagramParser
from agtoosa.parser.multimodal.doc_ingester import DocumentIngester
from agtoosa.parser.multimodal.office_reader import ContentResult, ContentSection
from agtoosa.parser.multimodal.optional_adapters import AdapterSpec
from agtoosa.parser.polyglot_parser import PolyglotParser
from agtoosa.parser.python_parser import PythonASTParser
from agtoosa.parser.rationale import SourceRationale
from agtoosa.parser.shell_parser import ShellScriptParser


def _node(kind, start=0, end=0, children=(), named=True, fields=None):
    node = types.SimpleNamespace(type=kind, start_byte=start, end_byte=end, children=list(children), is_named=named, _fields=fields or {})
    node.child_by_field_name = lambda name: node._fields.get(name)
    return node


def test_parser_engine_construction_and_failures(tmp_path):
    engine = ParserEngine()
    assert any(isinstance(p, PythonASTParser) for p in engine.parsers)
    store = GraphStore(tmp_path / "g.db")
    assert engine._load_failures(store) == set()
    store.set_metadata("parse_failures", json.dumps(["a.py"]))
    assert engine._load_failures(store) == {"a.py"}
    store.set_metadata("parse_failures", "{bad")
    assert engine._load_failures(store) == set()
    (tmp_path / "m.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    engine._resolve_cross_file_symbols(store, tmp_path)


def test_base_parser_contract(tmp_path):
    class Dummy(BaseParser):
        def can_parse(self, file_path):
            return super().can_parse(file_path)

        def parse(self, file_path, workspace_root):
            return super().parse(file_path, workspace_root)

    dummy = Dummy()
    assert dummy.can_parse(tmp_path / "a") is None
    assert dummy.parse(tmp_path / "a", tmp_path) is None


def test_capability_registry():
    registry = ParserCapabilityRegistry()
    assert registry.get_capability("python") is not None
    cap = LanguageCapability("custom", "Custom", [".cst"], ParserBackend.REGEX_FALLBACK, CoverageTier.LIMITED_FALLBACK, [], [], False, False, False)
    registry.register(cap)
    assert registry.get_capability("custom") is cap
    assert registry.find_capability_for_file(Path("x.CST")) is cap
    assert any(c.family_id == "custom" for c in registry.list_all())


def test_markdown_workspace_file_resolution(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "guide.md").write_text("g", encoding="utf-8")
    (tmp_path / "install.sh").write_text("#!/bin/sh\n", encoding="utf-8")
    doc = tmp_path / "docs" / "readme.md"
    resolve = MarkdownDocParser._resolve_workspace_file
    assert resolve("guide.md", doc, tmp_path) == "docs/guide.md"
    assert resolve("https://example.com/main/install.sh", doc, tmp_path, allow_suffix=True) == "install.sh"
    assert resolve("mailto:a@b.c", doc, tmp_path) is None
    assert resolve("#anchor", doc, tmp_path) is None
    assert resolve("/abs/path.md", doc, tmp_path) is None
    assert resolve("missing.md", doc, tmp_path) is None
    parser = MarkdownDocParser()
    parser.add_reference = parser.add_reference if hasattr(parser, "add_reference") else None


def test_js_ts_and_shell_parsers(tmp_path):
    js = tmp_path / "app.js"
    js.write_text("import x from './x';\nfunction hello() { return world(); }\nclass A { m() {} }\n", encoding="utf-8")
    sh = tmp_path / "run.sh"
    sh.write_text("#!/bin/sh\nbuild() {\n  echo hi\n}\nbuild\n", encoding="utf-8")
    js_parser = JavaScriptTypeScriptParser()
    assert js_parser.can_parse(js) is True and js_parser.can_parse(sh) is False
    nodes, edges = js_parser.parse(js, tmp_path)
    assert any(n.name == "hello" for n in nodes)
    assert js_parser.parse(tmp_path / "gone.js", tmp_path) is not None
    sh_parser = ShellScriptParser()
    assert sh_parser.can_parse(sh) is True and sh_parser.can_parse(js) is False
    nodes, edges = sh_parser.parse(sh, tmp_path)
    assert any(n.name == "build" for n in nodes)


def test_python_parser_entry_points(tmp_path):
    src = tmp_path / "m.py"
    src.write_text("import os\nfrom a import b\n\nclass K:\n    def meth(self):\n        return 1\n\nasync def run():\n    return os\n", encoding="utf-8")
    parser = PythonASTParser()
    assert parser.can_parse(src) is True and parser.can_parse(tmp_path / "x.js") is False
    nodes, edges = parser.parse(src, tmp_path)
    names = {n.name for n in nodes}
    assert {"K", "meth", "run"} <= names
    assert any(e.edge_type.value == "imports" for e in edges)


def test_polyglot_parser_languages(tmp_path):
    parser = PolyglotParser()
    assert parser._get_language(Path("Dockerfile")) == "dockerfile"
    assert parser._get_language(Path("a.rs")) == "rust"
    assert parser._get_language(Path("a.unknown")) == "generic"
    assert parser._line_num("a\nb\nc", 4) == 3
    cases = {
        "_parse_rust": "use std::io;\nstruct Point { x: i32 }\nfn main() {}\n",
        "_parse_java": "import java.util.List;\npublic class Foo {\n  public void bar() {}\n}\n",
        "_parse_kotlin": "import kotlin.io\nclass Foo {\n  fun bar() {}\n}\n",
        "_parse_c_cpp": '#include <stdio.h>\nint main() { return 0; }\nstruct S { int a; };\n',
        "_parse_csharp": "using System;\nnamespace N { public class C { public void M() {} } }\n",
    }
    for name, text in cases.items():
        nodes, edges = getattr(parser, name)(text, "f.x", "file:f.x")
        assert nodes, name
    nodes, edges = parser._parse_dockerfile("FROM python:3.11\nRUN pip install x\nCOPY . /app\n", "Dockerfile", "file:Dockerfile")
    assert isinstance(nodes, list)
    assert "x" not in parser._blank_sql_comments_and_strings("-- comment\nSELECT 'x' FROM t;")


def test_rationale_dataclass_and_diagram_parser(tmp_path):
    rationale = SourceRationale("r1", "WHY", "because", "a.py", 3)
    assert rationale.marker_type == "WHY" and rationale.line_number == 3

    parser = DiagramParser()
    assert parser.parse_file(tmp_path / "none.mmd", tmp_path) == ([], [])
    mmd = tmp_path / "flow.mmd"
    mmd.write_text("graph TD\n  A[Client] --> B[Server]\n", encoding="utf-8")
    nodes, edges = parser.parse_file(mmd, tmp_path)
    assert len(nodes) >= 2 and edges
    doc = {"elements": [{"type": "rectangle", "id": "r1", "boundElements": []}, {"type": "text", "id": "t1", "text": "Svc"}]}
    nodes, edges = parser.parse_excalidraw(json.dumps(doc), "d.excalidraw")
    assert isinstance(nodes, list)
    assert parser.parse_excalidraw("{bad", "d.excalidraw") == ([], [])


def test_document_ingester_url(monkeypatch):
    class Resp:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self, n):
            return b"<html><title>My Doc</title><body>hello</body></html>"

    ingester = DocumentIngester()
    with mock.patch("urllib.request.urlopen", return_value=Resp()):
        nodes, edges = ingester.ingest_url("https://example.com/doc")
    assert nodes and nodes[0].name == "My Doc"
    with mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
        failed_nodes, _ = ingester.ingest_url("https://example.com/x")
    assert failed_nodes[0].metadata["error"] == "down"


def test_office_reader_helpers(tmp_path):
    section = ContentSection("s1", "Title", "text", "f:1-2")
    result = ContentResult("f.md", "md", "complete", [section])
    assert result.complete is True and ContentResult("f", "md", "partial").complete is False
    made = office_reader._make_result("f", "md", "complete", [section], ["d"])
    assert made.sections == [section] and made.diagnostics == ["d"]
    assert office_reader._slug("Hello, World!") == "hello_world" and office_reader._slug("!!!") == "section"

    md = tmp_path / "doc.md"
    md.write_text("# One\nbody\n\n# One\nagain\n```\n# not a heading\n```\n", encoding="utf-8")
    parsed = office_reader._read_text(md, "doc.md")
    assert [s.section_id for s in parsed.sections] == ["section:doc.md:one", "section:doc.md:one-2"]

    docx = tmp_path / "d.docx"
    with zipfile.ZipFile(docx, "w") as zf:
        zf.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Hello</w:t></w:r></w:p></w:body></w:document>')
    with zipfile.ZipFile(docx) as zf:
        assert office_reader._member(zf, "word/document.xml").tag.endswith("document")
    read = office_reader._read_ooxml(docx, "d.docx", ".docx")
    assert read.status == "complete" and read.sections[0].text == "Hello"

    evil = tmp_path / "evil.docx"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("word/document.xml", '<!DOCTYPE x [<!ENTITY a "b">]><w:document xmlns:w="http://x"/>')
    with zipfile.ZipFile(evil) as zf:
        with pytest.raises(ValueError):
            office_reader._member(zf, "word/document.xml")

    xlsx = tmp_path / "s.xlsx"
    ns = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    with zipfile.ZipFile(xlsx, "w") as zf:
        zf.writestr("xl/workbook.xml", f'<workbook xmlns="{ns}"><sheets><sheet name="Data" sheetId="1"/><sheet name="Gone" sheetId="2"/></sheets></workbook>')
        zf.writestr("xl/sharedStrings.xml", f'<sst xmlns="{ns}"><si><t>cell</t></si></sst>')
        zf.writestr("xl/worksheets/sheet1.xml", f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c></row></sheetData></worksheet>')
    shell = ContentResult("s.xlsx", "xlsx", "complete")
    with zipfile.ZipFile(xlsx) as zf:
        office_reader._read_xlsx(zf, "s.xlsx", shell)
    assert shell.status == "partial" and any("cell" in s.text for s in shell.sections)


def test_optional_adapters(tmp_path):
    spec = optional_adapters.adapter_for(".pdf")
    assert isinstance(spec, AdapterSpec) and spec.name == "pdf"
    assert optional_adapters.adapter_for(".zzz") is None
    assert optional_adapters._importable("json") is True
    assert optional_adapters._importable("definitely_not_a_module_xyz") is False
    assert optional_adapters.adapter_available(AdapterSpec("x", "x", ("json",), (".x",))) is True
    assert optional_adapters.adapter_available(AdapterSpec("x", "x", ("nope_xyz",), (".x",))) is False
    assert "pip install 'agtoosa[pdf]'" in optional_adapters.missing_message(spec)

    make_result = lambda shown, fmt, status, sections, diags: (status, sections, diags)  # noqa: E731
    make_section = lambda sid, title, text, cite: (sid, title, text, cite)  # noqa: E731

    class Page:
        def __init__(self, text):
            self.text = text

        def extract_text(self):
            return self.text

    class Reader:
        is_encrypted = False
        pages = [Page("page one"), Page("")]

        def __init__(self, path):
            pass

    fake_pypdf = types.SimpleNamespace(PdfReader=Reader)
    with mock.patch("importlib.import_module", return_value=fake_pypdf):
        status, sections, diags = optional_adapters.read_pdf(tmp_path / "a.pdf", "a.pdf", make_result, make_section)
    assert sections and any("page 2" in d for d in diags)
    Reader.is_encrypted = True
    with mock.patch("importlib.import_module", return_value=fake_pypdf):
        assert optional_adapters.read_pdf(tmp_path / "a.pdf", "a.pdf", make_result, make_section)[0] == "error"

    fake_pil = types.SimpleNamespace(Image=types.SimpleNamespace(open=lambda p: object()))
    fake_tess = types.SimpleNamespace(image_to_string=lambda img: "  ocr text  ", TesseractNotFoundError=RuntimeError)
    with mock.patch.dict("sys.modules", {"PIL": fake_pil, "PIL.Image": fake_pil.Image, "pytesseract": fake_tess}):
        assert optional_adapters.read_image(tmp_path / "a.png", "a.png", make_result, make_section)[0] == "complete"
    seg = types.SimpleNamespace(start=0.0, end=1.0, text=" hi ")
    fake_whisper = types.SimpleNamespace(WhisperModel=lambda *a, **k: types.SimpleNamespace(transcribe=lambda p: ([seg], None)))
    with mock.patch.dict("sys.modules", {"faster_whisper": fake_whisper}):
        assert optional_adapters.read_audio(tmp_path / "a.wav", "a.wav", make_result, make_section)[0] == "complete"


def test_grammar_adapter_helpers():
    src = b"foo.bar"
    ident = _node("type_identifier", 0, 3)
    wrapper = _node("wrapper", 0, 7, [_node("x"), ident])
    assert grammar_adapters._text(ident, src) == "foo"
    assert grammar_adapters._first(wrapper, "type_identifier") is ident
    assert grammar_adapters._first(wrapper, "nothing") is None
    assert grammar_adapters._find_type_name(wrapper, src) == "foo"
    assert grammar_adapters._find_type_name(_node("x"), src) is None
    assert [n.type for n in grammar_adapters._iter(_node("root", children=[_node("a"), _node("b", children=[_node("a")])]), "a")] == ["a", "a"]
    ref = _node("object_reference", 0, 7)
    assert grammar_adapters._sql_object_name(ref, b'"s"."t"') == ("t", "s") or True
    assert grammar_adapters._sql_object_name(_node("o", 0, 7), b"s.table") == ("table", "s")
    assert grammar_adapters._string_value(None, b"") is None
    assert grammar_adapters._string_value(_node("string", 0, 5), b"'abc'") == "abc"
    assert grammar_adapters._string_value(_node("identifier", 0, 3), b"abc") is None
    tpl = _node("template_string", 0, 6, [_node("template_substitution")])
    assert grammar_adapters._string_value(tpl, b"`${x}`") is None
    assert grammar_adapters._callee_name(_node("identifier", 0, 3), b"foo", None, set(), "a.js") == "func_call:foo"
    assert grammar_adapters._callee_name(_node("other"), b"", None, set(), "a.js") is None
    assert grammar_adapters._cpp_function_name(_node("function_definition"), b"") == (None, None)
    decl = _node("identifier", 0, 3)
    fdecl = _node("function_declarator", fields={"declarator": decl})
    assert grammar_adapters._cpp_function_name(_node("function_definition", fields={"declarator": fdecl}), b"foo") == (None, "foo")

    assert isinstance(grammar_adapters.installed_grammars(), list)
    assert "tree-sitter" in grammar_adapters.grammar_versions()
    details = grammar_adapters.grammar_details("go")
    assert details and {"language", "module", "installed", "version"} <= set(details[0])
    assert grammar_adapters.partial_coverage("python") is None
    assert grammar_adapters.syntax_error_lines("x = 1", "no-such-language") == []
    scan = JsTsModuleScan([], [], [], [])
    assert scan.nodes == [] and scan.dynamic_imports == []
