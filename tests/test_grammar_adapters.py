"""Grammar adapters are optional, truthful about availability, and fall back cleanly."""
import pytest

from agtoosa.parser import grammar_adapters as ga
from agtoosa.parser.capabilities import CAPABILITY_REGISTRY
from agtoosa.parser.polyglot_parser import PolyglotParser

GO = '''package demo

import "fmt"

type Shelf struct{}
type Bin struct{}
type Sizer interface{ Size() int }

func New() *Shelf { return &Shelf{} }
func (s *Shelf) Add() { fmt.Println("x") }
func (b Bin) Name() string { return "b" }
'''


def test_unavailable_grammar_falls_back_and_reports_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"go": None})
    assert ga.parse_go(GO, "d.go", "file:d.go") is None
    assert ga.active_backend("go") == "regex_fallback"
    assert CAPABILITY_REGISTRY.effective("go")[0] == "regex_fallback"
    nodes, _ = PolyglotParser()._parse_go(GO, "d.go", "file:d.go")  # regex path still works
    assert any(n.name == "Shelf" for n in nodes)


def test_python_family_never_claims_a_grammar_backend():
    assert CAPABILITY_REGISTRY.effective("python")[0] == "python_ast"
    assert not ga.available("python")


def test_go_receiver_methods_are_qualified_and_contained():
    pytest.importorskip("tree_sitter_go")
    nodes, edges = ga.parse_go(GO, "d.go", "file:d.go")
    ids = {n.id for n in nodes}
    assert {"class:d.go:Shelf", "class:d.go:Bin", "class:d.go:Sizer", "func:d.go:New",
            "func:d.go:Shelf.Add", "func:d.go:Bin.Name", "import:d.go:fmt"} <= ids
    pairs = {(e.source_id, e.target_id) for e in edges}
    assert ("class:d.go:Shelf", "func:d.go:Shelf.Add") in pairs
    assert CAPABILITY_REGISTRY.effective("go") == ("tree_sitter", "grammar_backed")


def test_malformed_go_does_not_crash():
    pytest.importorskip("tree_sitter_go")
    nodes, _ = ga.parse_go("package x\nfunc (", "x.go", "file:x.go")
    assert isinstance(nodes, list)


TS = '''
// function commentedOut() {}
const s = "function fake() {}";
export class Base {}
export class Repo extends Base {
  find(id: string): number { return 1; }
  save() { const helper = () => 1; return helper(); }
}
export function top(): void {
  const inner = (x: number) => x;
}
'''


def test_ts_unavailable_reports_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"javascript": None, "typescript": None, "tsx": None})
    assert ga.parse_js_ts_declarations(TS, "a.ts", "file:a.ts", ".ts") is None
    assert CAPABILITY_REGISTRY.effective("javascript_typescript")[0] == "regex_fallback"


def test_ts_methods_qualified_nested_owned_and_no_ghosts():
    pytest.importorskip("tree_sitter_typescript")
    nodes, edges = ga.parse_js_ts_declarations(TS, "a.ts", "file:a.ts", ".ts")
    ids = {n.id for n in nodes}
    assert {"class:a.ts:Base", "class:a.ts:Repo", "func:a.ts:Repo.find", "func:a.ts:Repo.save",
            "func:a.ts:top", "func:a.ts:inner", "func:a.ts:helper"} == ids
    assert not any("fake" in i or "commentedOut" in i for i in ids)
    pairs = {(e.source_id, e.edge_type.value if hasattr(e.edge_type, "value") else e.edge_type, e.target_id) for e in edges}
    assert ("class:a.ts:Repo", "contains", "func:a.ts:Repo.find") in pairs
    assert ("func:a.ts:top", "contains", "func:a.ts:inner") in pairs
    assert ("class:a.ts:Repo", "inherits", "type:Base") in pairs


def test_js_and_tsx_parse_with_matching_grammar():
    pytest.importorskip("tree_sitter_javascript")
    pytest.importorskip("tree_sitter_typescript")
    js = ga.parse_js_ts_declarations("class A { go() {} }\nfunction f() {}", "a.js", "file:a.js", ".js")
    assert {n.id for n in js[0]} == {"class:a.js:A", "func:a.js:A.go", "func:a.js:f"}
    tsx = ga.parse_js_ts_declarations("const C = () => <div/>;", "a.tsx", "file:a.tsx", ".tsx")
    assert {n.id for n in tsx[0]} == {"func:a.tsx:C"}


MOD = '''import type { A } from "a";
import b from 'b';
export * from "c";
const x = require("d");
const y = require(name);
import("e");
import(mod);
// import z from "zzz"
const s = "import q from 'qqq'";
function top() { foo.bar(1); items.forEach((i) => { baz(i); }); setTimeout(() => { top(); }, 0); }
class K { m() { top(); } }
function ( {
'''


def test_module_scan_imports_dynamic_calls_and_errors():
    pytest.importorskip("tree_sitter_typescript")
    scan = ga.scan_js_ts_module(MOD, "a.ts", "file:a.ts", ".ts")
    imports = {n.name for n in scan.nodes if n.node_type.value == "import"}
    assert {"a", "b", "c", "d", "e"} <= imports
    assert not {"zzz", "qqq"} & imports, "comments and strings never create imports"
    assert len(scan.dynamic_imports) == 2  # require(name) and import(mod)
    assert scan.syntax_error_lines, "syntax errors are flagged"
    calls = {(e.source_id.split(":")[-1], e.target_id.split(":")[-1], bool(e.metadata.get("deferred")))
             for e in scan.edges if e.edge_type.value == "calls"}
    assert ("K.m", "top", False) in calls and ("top", "forEach", False) not in calls
    assert ("top", "baz", True) in calls, "callback calls are tagged deferred"
    assert ("top", "setTimeout", False) in calls


def test_member_calls_on_unknown_receivers_are_not_guessed():
    pytest.importorskip("tree_sitter_typescript")
    scan = ga.scan_js_ts_module(
        "class C { find() { return lookup(this.items, 1); } run() { this.find(); items.find(1); } }\n"
        "function lookup(items, id) { return items.find(id); }", "a.ts", "file:a.ts", ".ts")
    pairs = {(e.source_id.split(":")[-1], e.target_id.split(":")[-1]) for e in scan.edges if e.edge_type.value == "calls"}
    assert ("C.find", "lookup") in pairs and ("C.run", "C.find") in pairs
    assert ("lookup", "find") not in pairs and ("C.run", "find") not in pairs


def test_type_only_import_is_type_edge():
    pytest.importorskip("tree_sitter_typescript")
    scan = ga.scan_js_ts_module('import type { A } from "a";', "a.ts", "file:a.ts", ".ts")
    assert scan.edges[0].edge_type.value == "type_depends_on"


def test_deferred_calls_do_not_form_cycles(tmp_path):
    pytest.importorskip("tree_sitter_typescript")
    from agtoosa.graph.metrics import MetricsEngine
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine
    (tmp_path / "a.ts").write_text(
        "function a() { b(); }\nfunction b() { setTimeout(() => { a(); }, 1); }\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store)
    assert MetricsEngine(store).detect_cycles() == []
    (tmp_path / "a.ts").write_text("function a() { b(); }\nfunction b() { a(); }\n", encoding="utf-8")
    ParserEngine().index_workspace(tmp_path, store)
    assert MetricsEngine(store).detect_cycles(), "synchronous mutual calls are still a cycle"


def test_regex_fallback_still_reports_imports_without_grammar(monkeypatch, tmp_path):
    monkeypatch.setattr(ga, "_PARSERS", {"javascript": None, "typescript": None, "tsx": None})
    from agtoosa.parser.js_ts_parser import JavaScriptTypeScriptParser
    f = tmp_path / "a.ts"
    f.write_text('import b from "b";\n', encoding="utf-8")
    nodes, _ = JavaScriptTypeScriptParser().parse(f, tmp_path)
    assert any(n.name == "b" for n in nodes)


CLASS_LIKE = {
    "rust": ("a.rs", "pub struct A { n: u32 }\nimpl A { pub fn m(&self) {} }\nfn free() { let _s = \"fn fake() {}\"; }\n// fn gone() {}",
             {"class:a.rs:A", "func:a.rs:A.m", "func:a.rs:free"}),
    "java": ("A.java", "class A { A() {} void m() {} class In { void n() {} } }\n// void gone() {}",
             {"class:A.java:A", "class:A.java:In", "func:A.java:A.A", "func:A.java:A.m", "func:A.java:In.n"}),
    "csharp": ("A.cs", "namespace N { class A { public void M() {} } struct S { int F() { return 1; } } }\n// void Gone() {}",
               {"class:A.cs:A", "class:A.cs:S", "func:A.cs:A.M", "func:A.cs:S.F"}),
    "cpp": ("a.cpp", "class A { public: int m(); };\nint A::m() { return 1; }\nint free() { return 0; }\n// int gone() {}",
            {"class:a.cpp:A", "func:a.cpp:A.m", "func:a.cpp:free"}),
}


@pytest.mark.parametrize("lang", sorted(CLASS_LIKE))
def test_class_like_adapters_qualify_methods_and_ignore_comments(lang):
    mod = {"rust": "tree_sitter_rust", "java": "tree_sitter_java", "csharp": "tree_sitter_c_sharp", "cpp": "tree_sitter_cpp"}[lang]
    pytest.importorskip(mod)
    name, src, want = CLASS_LIKE[lang]
    nodes, edges = ga.parse_class_like(lang, src, name, f"file:{name}")
    assert {n.id for n in nodes} == want


def test_nested_type_is_owned_by_outer_type():
    pytest.importorskip("tree_sitter_java")
    nodes, edges = ga.parse_class_like("java", "class A { class In { } }", "A.java", "file:A.java")
    assert ("class:A.java:A", "class:A.java:In") in {(e.source_id, e.target_id) for e in edges}


def test_overloaded_methods_keep_distinct_ids():
    pytest.importorskip("tree_sitter_java")
    src = "class Calc {\n  int add(int a, int b) { return a + b; }\n  double add(double a, double b) { return a + b; }\n}\n"
    nodes, edges = ga.parse_class_like("java", src, "Calc.java", "file:Calc.java")
    ids = {n.id for n in nodes}
    assert {"class:Calc.java:Calc", "func:Calc.java:Calc.add", "func:Calc.java:Calc.add#2"} == ids
    assert all(any(e.target_id == i for e in edges) for i in ids)


@pytest.mark.parametrize("lang,family", [("rust", "rust"), ("java", "jvm"), ("csharp", "csharp"), ("cpp", "cpp")])
def test_class_like_unavailable_falls_back(lang, family, monkeypatch):
    absent = {lang: None}
    if family == "jvm":
        absent["kotlin"] = None
    monkeypatch.setattr(ga, "_PARSERS", absent)
    assert ga.parse_class_like(lang, "class A {}", "a", "file:a") is None
    assert "tree_sitter" not in CAPABILITY_REGISTRY.effective(family)[0]


SHELL = '''#!/bin/sh
# fake() { :; }
source env.sh
backup() { tar cf out; }
function restore { tar xf out; }
msg="cleanup() { :; }"
'''


def test_shell_unavailable_falls_back_and_reports_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"shell": None})
    assert ga.parse_shell(SHELL, "ops.sh", "file:ops.sh") is None
    assert ga.active_backend("shell") == "regex_fallback"
    assert CAPABILITY_REGISTRY.effective("shell")[0] == "regex_fallback"


def test_shell_grammar_ignores_comments_strings_and_reads_bare_function():
    pytest.importorskip("tree_sitter_bash")
    nodes, edges = ga.parse_shell(SHELL, "ops.sh", "file:ops.sh")
    assert {n.id for n in nodes} == {"func:ops.sh:backup", "func:ops.sh:restore"}
    assert all(n.metadata.get("backend") == "tree_sitter" for n in nodes)
    assert {(e.source_id, e.target_id) for e in edges} == {
        ("file:ops.sh", "func:ops.sh:backup"),
        ("file:ops.sh", "func:ops.sh:restore"),
    }
    assert CAPABILITY_REGISTRY.effective("shell") == ("tree_sitter", "grammar_backed")


def test_shell_parser_keeps_source_imports_with_grammar(tmp_path):
    pytest.importorskip("tree_sitter_bash")
    from agtoosa.parser.shell_parser import ShellScriptParser
    path = tmp_path / "ops.sh"
    path.write_text(SHELL, encoding="utf-8")
    nodes, _ = ShellScriptParser().parse(path, tmp_path)
    names = {n.name for n in nodes}
    assert {"backup", "restore", "env.sh"} <= names
    assert not {"fake", "cleanup"} & names


def test_jvm_reports_partial_grammar_coverage_when_only_java_is_installed(monkeypatch):
    pytest.importorskip("tree_sitter_java")
    monkeypatch.setattr(ga, "_PARSERS", {"java": ga._parser_for("java"), "kotlin": None})
    backend, tier = CAPABILITY_REGISTRY.effective("jvm")
    assert backend.endswith("java=tree_sitter") and tier != "grammar_backed", "Kotlin is still regex"


KOTLIN = '''// fun commentedOut() {}
package demo
import kotlin.math.max

val text = "class Ghost { fun gone() {} }"

interface Shape {
    fun area(): Double
}

class Circle(val r: Double) : Shape {
    override fun area(): Double = 3.14 * r * r

    companion object {
        fun unit(): Circle = Circle(1.0)
    }

    class Helper {
        fun assist() {}
    }
}

object Util {
    fun help(): Int {
        return 1
    }
}

fun top() {}
'''


def test_kotlin_grammar_qualifies_nested_companion_and_ignores_ghosts():
    pytest.importorskip("tree_sitter_kotlin")
    nodes, edges = ga.parse_class_like("kotlin", KOTLIN, "demo.kt", "file:demo.kt")
    ids = {n.id for n in nodes}
    assert {"class:demo.kt:Shape", "class:demo.kt:Circle", "class:demo.kt:Helper",
            "class:demo.kt:Util", "func:demo.kt:Shape.area", "func:demo.kt:Circle.area",
            "func:demo.kt:Circle.unit", "func:demo.kt:Helper.assist",
            "func:demo.kt:Util.help", "func:demo.kt:top"} == ids
    assert not any("commentedOut" in i or "Ghost" in i or "gone" in i for i in ids)
    pairs = {(e.source_id, e.target_id) for e in edges}
    assert ("file:demo.kt", "class:demo.kt:Circle") in pairs
    assert ("class:demo.kt:Circle", "class:demo.kt:Helper") in pairs
    assert ("class:demo.kt:Circle", "func:demo.kt:Circle.area") in pairs
    assert ("class:demo.kt:Circle", "func:demo.kt:Circle.unit") in pairs
    assert ("class:demo.kt:Helper", "func:demo.kt:Helper.assist") in pairs
    assert ("file:demo.kt", "func:demo.kt:top") in pairs


def test_jvm_reports_full_grammar_backend_with_java_and_kotlin():
    pytest.importorskip("tree_sitter_java")
    pytest.importorskip("tree_sitter_kotlin")
    assert ga.available("jvm")
    assert CAPABILITY_REGISTRY.effective("jvm") == ("tree_sitter", "grammar_backed")


def test_kotlin_unavailable_falls_back(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"kotlin": None})
    assert ga.parse_class_like("kotlin", KOTLIN, "demo.kt", "file:demo.kt") is None


def test_kotlin_parser_keeps_imports_and_uses_grammar_symbols(tmp_path):
    pytest.importorskip("tree_sitter_kotlin")
    path = tmp_path / "demo.kt"
    path.write_text(KOTLIN, encoding="utf-8")
    nodes, _ = PolyglotParser().parse(path, tmp_path)
    ids = {n.id for n in nodes}
    assert {"import:demo.kt:kotlin.math.max", "class:demo.kt:Circle",
            "func:demo.kt:Circle.area", "func:demo.kt:top"} <= ids
    assert not any("commentedOut" in i or "Ghost" in i or "func:demo.kt:area" in i for i in ids)


def test_sql_comments_and_strings_never_create_tables():
    nodes, _ = PolyglotParser()._parse_sql(
        "-- CREATE TABLE a (x INT);\n/* CREATE TABLE b (x INT); */\nCREATE TABLE c (x INT);\n"
        "INSERT INTO c VALUES ('CREATE TABLE d (x INT)');", "s.sql", "file:s.sql")
    assert {n.name for n in nodes} == {"c"}


SQL = '''-- CREATE TABLE ghost_line (x INT);
/* CREATE TABLE ghost_block (x INT); */
CREATE TABLE IF NOT EXISTS public.users (id INT PRIMARY KEY);
CREATE TABLE "orders" (id INT, user_id INT REFERENCES users(id));
CREATE OR REPLACE VIEW active AS SELECT id FROM users;
INSERT INTO users VALUES ('CREATE TABLE ghost_string (x INT)');
'''


def test_sql_grammar_extracts_tables_views_schemas_and_references():
    pytest.importorskip("tree_sitter_sql")
    nodes, edges = ga.parse_sql(SQL, "s.sql", "file:s.sql")
    names = {n.name: n for n in nodes}
    assert set(names) == {"users", "orders", "active"}
    assert names["users"].metadata == {"kind": "table", "schema": "public", "backend": "tree_sitter"}
    assert names["orders"].metadata["kind"] == "table"
    assert names["active"].metadata["kind"] == "view"
    pairs = {(e.source_id, e.edge_type.value, e.target_id) for e in edges}
    assert ("file:s.sql", "contains", "class:s.sql:users") in pairs
    assert ("file:s.sql", "references", "class:users") in pairs
    assert CAPABILITY_REGISTRY.effective("sql") == ("tree_sitter", "grammar_backed")


def test_sql_unavailable_falls_back_to_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"sql": None})
    assert ga.parse_sql(SQL, "s.sql", "file:s.sql") is None
    assert CAPABILITY_REGISTRY.effective("sql") == ("regex_fallback", "limited_fallback")
    nodes, _ = PolyglotParser()._parse_sql(SQL, "s.sql", "file:s.sql")
    assert {"users", "orders", "active"} <= {n.name for n in nodes}


DOCKERFILE = '''# FROM ghost AS phantom
FROM node:20 AS build
RUN echo "FROM fake AS inner"
ARG VER=1
FROM nginx:1.27 AS serve
COPY --from=build /app /app
'''


def test_dockerfile_grammar_extracts_stages_and_base_imports():
    pytest.importorskip("tree_sitter_dockerfile")
    nodes, edges = ga.parse_dockerfile(DOCKERFILE, "Dockerfile", "file:Dockerfile")
    names = {n.name: n for n in nodes}
    assert set(names) == {"node:20", "nginx:1.27", "build", "serve"}
    assert names["build"].metadata == {"kind": "build_stage", "backend": "tree_sitter"}
    assert names["node:20"].metadata["stage"] == "build"
    pairs = {(e.source_id, e.edge_type.value, e.target_id) for e in edges}
    assert ("file:Dockerfile", "imports", "import:Dockerfile:node:20") in pairs
    assert ("file:Dockerfile", "contains", "class:Dockerfile:serve") in pairs
    assert "fake" not in names and "phantom" not in names
    assert CAPABILITY_REGISTRY.effective("dockerfile") == ("tree_sitter", "grammar_backed")


def test_dockerfile_unavailable_falls_back_to_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"dockerfile": None})
    assert ga.parse_dockerfile(DOCKERFILE, "Dockerfile", "file:Dockerfile") is None
    assert CAPABILITY_REGISTRY.effective("dockerfile") == ("regex_fallback", "limited_fallback")


def test_malformed_sql_and_dockerfile_do_not_crash():
    pytest.importorskip("tree_sitter_sql")
    pytest.importorskip("tree_sitter_dockerfile")
    assert isinstance(ga.parse_sql("CREATE TABLE (", "bad.sql", "file:bad.sql")[0], list)
    assert isinstance(ga.parse_dockerfile("FROM\n", "Dockerfile", "file:Dockerfile")[0], list)


def test_prisma_enum_relation_and_commented_model(tmp_path):
    from agtoosa.parser.frameworks import PrismaSchemaParser
    f = tmp_path / "s.prisma"
    f.write_text("// model Ghost { id Int }\nenum Role { A B }\nmodel U { id Int @id }\n"
                 "model P { id Int @id\n  u U @relation(fields: [id], references: [id]) }\n", encoding="utf-8")
    nodes, edges = PrismaSchemaParser.parse(f, tmp_path)
    ids = {n.id for n in nodes}
    assert {"table:U", "table:P", "enum:Role"} <= ids and "table:Ghost" not in ids
    assert ("table:P", "table:U") in {(e.source_id, e.target_id) for e in edges}


def test_prisma_strings_and_wrapped_attributes_are_ignored_correctly(tmp_path):
    from agtoosa.parser.frameworks import PrismaSchemaParser
    f = tmp_path / "s.prisma"
    f.write_text(
        'datasource db {\n  url = "model Fake { id Int } // not a comment"\n}\n'
        'model User {\n  id Int @id\n  team Team @relation(\n    fields: [teamId],\n    references: [id]\n  )\n}\n'
        'model Team {\n  id Int @id\n  name String\n}\n', encoding="utf-8")
    nodes, edges = PrismaSchemaParser.parse(f, tmp_path)
    ids = {n.id for n in nodes}
    assert {"table:User", "table:Team"} <= ids and "table:Fake" not in ids
    assert ("table:User", "table:Team") in {(e.source_id, e.target_id) for e in edges}


def test_capability_summary_reports_live_grammar_versions_and_selection():
    summary = CAPABILITY_REGISTRY.get_summary()
    assert "grammar_versions" in summary and "tree-sitter" in summary["grammar_versions"]
    sql = summary["families"]["sql"]
    assert any(g["module"] == "tree_sitter_sql" for g in sql["grammars"])
    prisma = CAPABILITY_REGISTRY.effective("prisma")
    assert prisma == ("specialized", "specialized")


def test_grammar_syntax_errors_are_recorded_on_file_nodes(tmp_path):
    pytest.importorskip("tree_sitter_sql")
    f = tmp_path / "bad.sql"
    f.write_text("CREATE TABLE (\n", encoding="utf-8")
    nodes, _ = PolyglotParser().parse(f, tmp_path)
    assert nodes[0].metadata.get("backend") == "tree_sitter"
    assert nodes[0].metadata.get("syntax_error_lines")


def test_parser_signature_tracks_installed_grammar_versions(tmp_path, monkeypatch):
    from agtoosa.parser import ParserEngine, grammar_adapters
    (tmp_path / "a.py").write_text("def fn():\n    return 1\n", encoding="utf-8")
    before = ParserEngine().parser_signature(tmp_path)
    monkeypatch.setattr(grammar_adapters, "grammar_versions", lambda: {"tree-sitter": "0.0.0-test"})
    after = ParserEngine().parser_signature(tmp_path)
    assert before != after


def test_all_language_families_declare_a_truthful_backend():
    summary = CAPABILITY_REGISTRY.get_summary()["families"]
    assert summary["python"]["backend"] == "python_ast"
    assert summary["prisma"]["backend"] == "specialized"
    assert summary["markdown"]["backend"] == "markdown_prose"
    for family in ("sql", "dockerfile"):
        backend = summary[family]["backend"]
        assert backend in ("tree_sitter", "regex_fallback")
        assert summary[family]["tier"] in ("grammar_backed", "limited_fallback")


# --- DEV-320 AC-5: ten grammar languages, truthful availability --------------------------

_DEV320_SAMPLES = {
    "go": 'package m\nimport "fmt"\n// func Ghost() {}\ntype S struct{}\nfunc Main() {}\n',
    "rust": 'use std::io;\nstruct S;\n// fn ghost() {}\nfn main() {}\n',
    "java": 'import java.util.List;\nclass A { void run() {} }\n',
    "kotlin": 'import a.b.C\nclass A { fun run() {} }\n',
    "c": '#include <stdio.h>\nstruct P { int x; };\nint main(void) { return 0; }\n',
    "cpp": '#include "a.h"\nclass A { void m(); };\nvoid A::m() {}\n',
    "csharp": 'using System;\nclass A { void Run() {} }\n',
    "ruby": 'require "json"\nclass A\n  def run; end\nend\n',
    "php": '<?php\nuse Foo\\Bar;\nclass A { function run() {} }\n',
    "scala": 'import a.b\nclass A { def run(): Unit = () }\n',
}


def test_dev320_ten_languages_registered():
    from agtoosa.parser import grammar_adapters as ga
    assert set(_DEV320_SAMPLES) == set(ga.GRAMMAR_LANGUAGES)
    assert len(ga.GRAMMAR_LANGUAGES) >= 10
    status = ga.grammar_availability()
    for lang in ga.GRAMMAR_LANGUAGES:
        assert status[lang] == ("available" if ga._parser_for(lang) is not None else "unavailable")


def test_dev320_available_languages_extract_functions_classes_imports():
    import pytest
    from agtoosa.parser import grammar_adapters as ga
    ran = 0
    for lang, src in _DEV320_SAMPLES.items():
        if ga._parser_for(lang) is None:
            continue
        ran += 1
        nodes, _ = ga.parse_declarations(lang, src, "f", "file:f")
        kinds = {n.node_type.value for n in nodes}
        assert {"function", "class", "import"} <= kinds, lang
        assert not any(n.name in ("Ghost", "ghost") for n in nodes), lang
    if not ran:
        pytest.skip("no DEV-320 grammar installed")


def test_dev320_missing_grammar_reports_unavailable(monkeypatch):
    from agtoosa.parser import grammar_adapters as ga
    monkeypatch.setitem(ga._GRAMMAR_MODULES, "scala", ("tree_sitter_definitely_missing", "language"))
    monkeypatch.delitem(ga._PARSERS, "scala", raising=False)
    assert ga.grammar_availability()["scala"] == "unavailable"
    assert ga.parse_declarations("scala", "class A", "f", "file:f") is None
    monkeypatch.delitem(ga._PARSERS, "scala", raising=False)


# --- DEV-345: the grammars are used when a workspace is indexed, not only when called directly ---

_DEV344_FILES = {
    "ruby": ("a.rb", 'require "json"\nclass Shop < Base\n  include Countable\n  # def ghost; end\n  def run; end\nend\n'),
    "php": ("a.php", '<?php\nuse Foo\\Bar;\nclass Shop { function run() {} /* function ghost() {} */ }\n'),
    "scala": ("a.scala", 'import a.b\nclass Shop { def run(): Unit = () /* def ghost() = 1 */ }\n'),
}


def _index_dev345(tmp_path, lang):
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine
    name, src = _DEV344_FILES[lang]
    (tmp_path / name).write_text(src, encoding="utf-8")
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(tmp_path, store)
    nodes = [n for n in store.get_all_nodes() if n.get("path") == name]
    return name, nodes, store.get_all_edges()


@pytest.mark.parametrize("lang", sorted(_DEV344_FILES))
def test_dev345_indexing_records_functions_classes_and_imports(tmp_path, lang):
    """DEV-345 AC-1: declarations reach the graph; Ruby keeps its mixin and inheritance edges."""
    from agtoosa.parser import grammar_adapters as ga
    if ga._parser_for(lang) is None:
        pytest.skip(f"{lang} grammar not installed")
    name, nodes, edges = _index_dev345(tmp_path, lang)
    kinds = {(n["node_type"], n["name"]) for n in nodes}
    assert ("class", "Shop") in kinds and ("function", "run") in kinds
    assert any(kind == "import" for kind, _ in kinds)
    assert not any(n["name"] == "ghost" for n in nodes)
    assert [n["name"] for n in nodes].count("run") == 1
    assert (f"class:{name}:Shop", f"func:{name}:Shop.run") in {(e["source_id"], e["target_id"]) for e in edges}
    if lang == "ruby":  # the regex facts the grammar does not produce are kept
        kept = {e["edge_type"] for e in edges if e["source_id"] == f"class:{name}:Shop"}
        assert {"mixes_in", "inherits"} <= kept


@pytest.mark.parametrize("lang", sorted(_DEV344_FILES))
def test_dev345_indexing_without_the_grammar_is_reported_truthfully(tmp_path, monkeypatch, lang):
    """DEV-345 AC-2: no grammar means a regex fallback for Ruby and unavailable for PHP and Scala."""
    from agtoosa.parser import grammar_adapters as ga
    from agtoosa.parser.capabilities import CAPABILITY_REGISTRY
    monkeypatch.setitem(ga._PARSERS, lang, None)
    name, nodes, _ = _index_dev345(tmp_path, lang)
    names = {n["name"] for n in nodes}
    assert name in names
    if lang == "ruby":
        assert {"Shop", "run"} <= names
        assert CAPABILITY_REGISTRY.effective(lang) == ("regex_fallback", "limited_fallback")
    else:
        assert names == {name}
        assert CAPABILITY_REGISTRY.effective(lang) == ("unavailable", "planned")


def test_dev345_existing_graph_is_reread_after_the_upgrade(tmp_path, monkeypatch):
    """DEV-345 AC-4: a graph built by the previous parser version re-reads unchanged files."""
    from agtoosa.graph.store import GraphStore
    from agtoosa.parser import ParserEngine
    assert ParserEngine.PARSER_VERSION >= 6
    (tmp_path / "a.rb").write_text("class Shop\nend\n", encoding="utf-8")
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    with monkeypatch.context() as older:
        older.setattr(ParserEngine, "PARSER_VERSION", 5)
        older.setattr(PolyglotParser, "parse", lambda self, path, root: ([], []))
        ParserEngine().index_workspace(tmp_path, store)
    assert not [n for n in store.get_all_nodes() if n["name"] == "Shop"]
    ParserEngine().index_workspace(tmp_path, store)
    assert [n for n in store.get_all_nodes() if n["name"] == "Shop"]
