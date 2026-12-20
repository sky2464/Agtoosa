"""Direct proofs for framework, event-lineage and symbol-resolver helpers (DEV-272)."""

import ast
import json

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.parser import resolver
from agtoosa.parser.event_lineage import PythonEventExtractor, TypeScriptEventExtractor
from agtoosa.parser.frameworks import PrismaParser, PrismaSchemaParser, PythonFrameworkExtractor, TypeScriptFrameworkExtractor
from agtoosa.parser.resolver import ResolutionCandidate, ResolutionResult, ResolutionStatus, SymbolResolver

PY_APP = '''
from fastapi import FastAPI, Depends
app = FastAPI()

def get_db():
    return 1

@app.get("/users")
def list_users(db=Depends(get_db)):
    return []

class Svc:
    def run(self):
        return 1
'''

PY_EVENTS = '''
from celery import Celery
app = Celery()

@app.task
def work():
    pass

def producer(producer):
    producer.send("orders", b"x")
    work.delay()
'''


def test_python_framework_extractor():
    extractor = PythonFrameworkExtractor()
    tree = ast.parse(PY_APP)
    nodes, edges = extractor.extract(PY_APP, "app.py", tree, "file:app.py")
    assert any(n.node_type.value == "endpoint" for n in nodes)
    call = ast.parse('@app.post("items")\ndef f(): pass').body[0].decorator_list[0]
    assert extractor._parse_route_decorator(call) == ("POST", "/items", "fastapi")
    bp = ast.parse('@bp.route("/x", methods=["PUT"])\ndef f(): pass').body[0].decorator_list[0]
    assert extractor._parse_route_decorator(bp) == ("PUT", "/x", "flask")
    assert extractor._parse_route_decorator(ast.parse("@plain\ndef f(): pass").body[0].decorator_list[0]) is None
    func = tree.body[3]
    collected = []
    extractor._extract_di_dependencies(func, "func:app.py:list_users", "app.py", collected)
    assert collected


def test_typescript_framework_extractor():
    extractor = TypeScriptFrameworkExtractor()
    content = ("app.get('/ping', handler);\n@Controller('cats')\nexport class CatsController {\n"
               "  constructor(private readonly svc: CatsService) {}\n  @Get('all')\n  findAll() {}\n}\n"
               "@Injectable()\nexport class CatsService {}\n")
    nodes, edges = extractor.extract(content, "src/cats.ts", "file:src/cats.ts")
    types = {n.node_type.value for n in nodes}
    assert "endpoint" in types


def test_prisma_parsers(tmp_path):
    schema = tmp_path / "schema.prisma"
    schema.write_text('// comment\nmodel User {\n  id Int @id\n  posts Post[] @relation("a")\n}\nmodel Post {\n  id Int @id\n  author User @relation(fields: [authorId], references: [id])\n  authorId Int\n}\n', encoding="utf-8")
    parser = PrismaParser()
    assert parser.can_parse(schema) is True and parser.can_parse(tmp_path / "a.py") is False
    nodes, edges = parser.parse(schema, tmp_path)
    assert {"User", "Post"} <= {n.name for n in nodes}
    assert PrismaSchemaParser.parse(tmp_path / "missing.prisma", tmp_path) is not None

    text = 'model A { // c\n  s String @default("}")\n}\n'
    blanked = PrismaSchemaParser._blank_comments_and_strings(text)
    assert len(blanked) == len(text) and "c" not in blanked.split("{")[1].split("\n")[0]
    blocks = list(PrismaSchemaParser._blocks("model A {\n  x Int\n}\nenum E {\n  V\n}\n"))
    assert [b[:2] for b in blocks] == [("model", "A"), ("enum", "E")]
    assert PrismaSchemaParser._relation_targets("  author User @relation(fields: [a])\n  id Int\n") == ["User"]


def test_event_lineage_extractors():
    tree = ast.parse(PY_EVENTS)
    py = PythonEventExtractor()
    nodes, edges = py.extract(tree, "events.py", "file:events.py")
    assert any(n.node_type.value == "topic" for n in nodes)
    ts = TypeScriptEventExtractor()
    content = "const q = new Queue('emails');\nproducer.send({ topic: 'orders', messages: [] });\nconsumer.subscribe({ topic: 'orders' });\n"
    nodes, edges = ts.extract(content, "events.ts", "file:events.ts")
    assert isinstance(nodes, list) and isinstance(edges, list)


def test_resolver_pure_helpers(tmp_path):
    assert resolver._is_test_file("tests/test_a.py") is True
    assert resolver._is_test_file("./pkg/test_a.py") is True
    assert resolver._is_test_file("pkg/a_test.go") is True
    assert resolver._is_test_file("pkg/a.py") is False and resolver._is_test_file("") is False
    assert resolver._module_key_from_path("pkg/sub/mod.py") == "pkg/sub/mod"
    assert resolver._module_key_from_path("pkg/__init__.py") == "pkg" and resolver._module_key_from_path("__init__.py") == ""
    assert resolver._module_matches_path("pkg/sub/mod.py", "sub/mod") is True
    assert resolver._module_matches_path("pkg/mod.py", "other") is False and resolver._module_matches_path("x.py", "") is True
    assert resolver._import_module_key("pkg.mod.Name", json.dumps({"module": "pkg.mod"}), {"pkg/mod"}) == "pkg/mod"
    assert resolver._import_module_key("pkg.mod", "{bad", {"pkg/mod"}) in ("pkg/mod", "")

    assert resolver._discover_monorepo_packages(tmp_path) == {}
    pkg = tmp_path / "packages" / "ui"
    pkg.mkdir(parents=True)
    (pkg / "package.json").write_text(json.dumps({"name": "@repo/ui"}), encoding="utf-8")
    (tmp_path / "pnpm-workspace.yaml").write_text("packages:\n  - 'packages/*'\n", encoding="utf-8")
    assert resolver._discover_monorepo_packages(tmp_path).get("@repo/ui") == "packages/ui"


def test_resolution_models_and_symbol_resolver(tmp_path):
    cand = ResolutionCandidate("func:a.py:f", "f", "function", "a.py")
    result = ResolutionResult(ResolutionStatus.RESOLVED, "func:a.py:f", [cand])
    data = result.to_dict()
    assert data["status"] == "resolved" and data["candidates"][0]["name"] == "f"
    assert ResolutionResult(ResolutionStatus.UNRESOLVED, reason="none").to_dict()["selected_id"] is None

    store = GraphStore(tmp_path / "g.db")
    sym = SymbolResolver(store, workspace_root=tmp_path)
    assert sym.resolve_alias("plain") == "plain"
    import sqlite3

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE edges (source_id TEXT, target_id TEXT, edge_type TEXT)")
    conn.execute("INSERT INTO edges VALUES ('class:m.py:K', 'func:m.py:K.go', 'contains')")
    klass = ResolutionCandidate("class:m.py:K", "K", "class", "m.py")
    method = ResolutionCandidate("func:m.py:K.go", "go", "function", "m.py")
    other = ResolutionCandidate("func:m.py:Z.run", "run", "function", "m.py")
    methods = sym._collect_methods_per_class(conn, {"class:m.py:K": klass}, {"func:m.py:K.go": method, "func:m.py:Z.run": other})
    assert methods["class:m.py:K"] == [method]

    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_k.py").write_text("from m import K\nk = K()\n", encoding="utf-8")
    rows = [("imp:1", "m.K", "tests/test_k.py", json.dumps({"module": "m", "name": "K"}))]
    imported, receivers = sym._collect_test_class_scopes(rows, {"K": [klass]})
    assert imported["tests/test_k.py"]["K"] == [klass] and receivers["tests/test_k.py"]["k"] == [klass]
    aliases = sym._collect_test_module_scopes([("imp:2", "pkg.mod", "tests/test_k.py", json.dumps({"module": "pkg", "name": "mod", "asname": "pm"}))], {"pkg/mod"})
    assert aliases["tests/test_k.py"]["pm"] == "pkg/mod"
